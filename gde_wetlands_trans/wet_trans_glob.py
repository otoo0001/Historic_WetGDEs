#!/usr/bin/env python3
"""
Integrated Analysis of WetGDE Data with Logging, Chunked Processing, and Disk Flushing
-------------------------------------------------------------------------------------
This script:
  1. Reads a NetCDF file (wetGDE; 1960–2019) and subsets it to 1980–2019.
  2. Reads a continent shapefile and a biome shapefile (with attribute "BIOME_NAME")
     and reprojects the continent file to a projected CRS (EPSG:6933) for accurate area
     calculations while leaving the biome file in its native CRS.
  3. Constructs a grid of cell centers from the NetCDF lat/lon arrays in chunks and assigns each cell
     a CONTINENT and biome via spatial join (dropping open ocean cells).
  4. Computes cell area (km²) for each grid cell.
  5. Computes monthly wet area per cell (cell area multiplied by binary wet mask).
  6. Aggregates monthly totals and then averages them over years for two periods:
       - Period 1: 1980–1999
       - Period 2: 2000–2019
  7. Plots multi-line time series per continent (one plot per period, with x=month and y=average wet area;
     one line per biome) and also plots monthly differences (absolute and percentage).
  8. Computes spatial trend maps: for each grid cell, the difference and percentage change in average wet area
     between the two periods.
  9. Computes total wet area per biome per continent and, using continent area from the continent shapefile,
     calculates the percentage of the continent covered.
 10. Demonstrates linear trend analysis (via linear regression) for a sample region.
 11. Additionally, merges the monthly data from the two periods to compute the monthly difference (absolute and percent)
     per (CONTINENT, biome) and plots these as multi‐line time series.
All major steps are logged with start and end times.
NOTE: This is an integrated example script – you might want to modularize it further.
"""

import os, sys, glob, time, warnings
import numpy as np, pandas as pd, xarray as xr
import geopandas as gpd
import matplotlib.pyplot as plt
from netCDF4 import Dataset
from shapely.geometry import Point
from shapely.vectorized import contains
from sklearn.linear_model import LinearRegression
from scipy import stats
import concurrent.futures
from tqdm import tqdm

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# ----------------------------
# Configuration and settings
# ----------------------------
TEST_MODE = False                # Process only a subset if True
TEST_CONTINENT = None   # Set to None to process all continents
USE_DEPTH_RULE = True           # e.g., only include cells where mode of GW_Data <= 5 m

# Time period settings
START_YEAR = 1980
MID_YEAR = 2000   # Period 1: 1980–1999; Period 2: 2000–2019
END_YEAR = 2019

# Define output folder – MODIFY this path as needed
BASE_OUTPUT_DIR = "/scratch-shared/otoo0001/paper_2/wetgdes_output_test/"
os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)
LOG_FILE = os.path.join(BASE_OUTPUT_DIR, "analysis_log.txt")

# Input file paths – MODIFY these paths as needed
NETCDF_FILE = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019bol/1960-2019_numeric.nc"
CONTINENT_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/WB_countries_Admin0_10m/WB_countries_Admin0_10m.shp"
BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"  # Attribute: "BIOME_NAME"
VAR_NAME = "wetGDE_numeric"  # wetGDE variable (1 if wet)

# Output plot filenames/templates
TIME_SERIES_PLOT_TEMPLATE = os.path.join(BASE_OUTPUT_DIR, "timeseries_{continent}_{period}.png")
SPATIAL_DIFF_PLOT = os.path.join(BASE_OUTPUT_DIR, "spatial_diff.png")
SPATIAL_PCT_CHANGE_PLOT = os.path.join(BASE_OUTPUT_DIR, "spatial_pct_change.png")
BAR_CHART_PLOT = os.path.join(BASE_OUTPUT_DIR, "biome_area_bar_chart.png")
LINEAR_TREND_PLOT = os.path.join(BASE_OUTPUT_DIR, "linear_trend_sample.png")
TIME_SERIES_DIFF_ABS_TEMPLATE = os.path.join(BASE_OUTPUT_DIR, "timeseries_diff_abs_{continent}.png")
TIME_SERIES_DIFF_PCT_TEMPLATE = os.path.join(BASE_OUTPUT_DIR, "timeseries_diff_pct_{continent}.png")
BIOME_AVG_CSV = os.path.join(BASE_OUTPUT_DIR, "monthly_avg_by_region.csv")

# ----------------------------
# Logging function
# ----------------------------
def log_message(msg):
    current_time = time.strftime("%Y-%m-%d %H:%M:%S")
    full_msg = f"{current_time} [INFO]: {msg}"
    print(full_msg, flush=True)
    with open(LOG_FILE, "a") as f:
        f.write(full_msg + "\n")

# ----------------------------
# Helper: Compute cell area (km²)
# ----------------------------
def cell_area(lat, dlat, dlon, R=6371.0):
    lat_rad = np.deg2rad(lat)
    dlat_rad = np.deg2rad(dlat)
    dlon_rad = np.deg2rad(dlon)
    return (R**2) * dlon_rad * (np.sin(lat_rad + dlat_rad/2) - np.sin(lat_rad - dlat_rad/2))

# ----------------------------
# Spatial join: assign grid cells to continent and biome in chunks
# ----------------------------
def assign_cells_to_regions(lats, lons, continent_shp, biome_shp, chunk_size=100):
    log_message("Building grid cell centers in chunks and assigning regions...")
    cont_gdf = gpd.read_file(continent_shp).to_crs("EPSG:6933")
    biome_gdf = gpd.read_file(biome_shp)
    if biome_gdf.crs is None:
        log_message("Biome shapefile has no CRS; assuming EPSG:4326.")
        biome_gdf = biome_gdf.set_crs("EPSG:4326")
    chunks = []
    ncols = len(lons)
    total_rows = len(lats)
    for start in tqdm(range(0, total_rows, chunk_size), desc="Processing chunks"):
        end = min(start + chunk_size, total_rows)
        sub_lats = lats[start:end]
        lon_grid, lat_grid = np.meshgrid(lons, sub_lats, indexing="xy")
        df_chunk = gpd.GeoDataFrame({
            "geometry": gpd.points_from_xy(lon_grid.ravel(), lat_grid.ravel())
        }, crs="EPSG:4326")
        df_chunk["cell_index"] = np.arange(start * ncols, start * ncols + df_chunk.shape[0])
        
        # Spatial join for continent
        df_cont = df_chunk.to_crs("EPSG:6933")
        joined_cont = gpd.sjoin(df_cont, cont_gdf[["CONTINENT", "geometry"]], how="left", predicate="within")
        joined_cont = joined_cont.groupby(joined_cont.index).first().reindex(df_chunk.index)
        df_chunk["CONTINENT"] = joined_cont["CONTINENT"].values
        
        # Spatial join for biome
        df_biome = df_chunk.to_crs(biome_gdf.crs)
        joined_biome = gpd.sjoin(df_biome, biome_gdf[["BIOME_NAME", "geometry"]], how="left", predicate="within")
        joined_biome = joined_biome.groupby(joined_biome.index).first().reindex(df_chunk.index)
        df_chunk["BIOME_NAME"] = joined_biome["BIOME_NAME"].values
        
        chunks.append(df_chunk)
    grid_regions = pd.concat(chunks, ignore_index=True)
    grid_regions = grid_regions.dropna(subset=["CONTINENT"]).reset_index(drop=True)
    log_message(f"Regions assigned: {len(grid_regions)} grid cells remain (open ocean dropped).")
    return grid_regions

# ----------------------------
# Aggregate monthly wet area by (CONTINENT, BIOME_NAME) with disk flushing
# ----------------------------
def aggregate_monthly_area(ds, grid_df, chunk_size=50):
    log_message("Aggregating monthly wet area from NetCDF data in chunks with disk flush...")
    time_index = pd.to_datetime(ds["time"].values)
    lats = ds["lat"].values
    lons = ds["lon"].values
    dlat = np.abs(lats[1] - lats[0])
    dlon = np.abs(lons[1] - lons[0])
    area_grid = np.empty((len(lats), len(lons)))
    for i, lat in enumerate(lats):
        area_grid[i, :] = cell_area(lat, dlat, dlon)
    wet_area = ds[VAR_NAME].data * area_grid  # shape: (time, lat, lon)
    n_time = wet_area.shape[0]
    valid_indices = grid_df["cell_index"].values

    temp_file = os.path.join(BASE_OUTPUT_DIR, "temp_aggregation.csv")
    if os.path.exists(temp_file):
        os.remove(temp_file)
    records = []
    for t in tqdm(range(n_time), desc="Processing time steps"):
        wet_flat = wet_area[t].ravel()
        temp_df = pd.DataFrame({
            "cell_index": valid_indices,
            "wet_area": wet_flat[valid_indices]
        })
        temp_df["time"] = time_index[t]
        records.append(temp_df)
        if (t + 1) % chunk_size == 0:
            chunk_df = pd.concat(records, ignore_index=True)
            chunk_df.to_csv(temp_file, mode="a", header=not os.path.exists(temp_file), index=False)
            records = []
    if records:
        chunk_df = pd.concat(records, ignore_index=True)
        chunk_df.to_csv(temp_file, mode="a", header=not os.path.exists(temp_file), index=False)
    log_message(f"Intermediate aggregation data saved to {temp_file}")

    # Ensure the 'time' column is parsed as datetime
    wet_df = pd.read_csv(temp_file)
    wet_df["time"] = pd.to_datetime(wet_df["time"], errors="coerce")
    os.remove(temp_file)
    wet_df["year"] = wet_df["time"].dt.year
    wet_df["month"] = wet_df["time"].dt.month
    merged = pd.merge(grid_df[["cell_index", "CONTINENT", "BIOME_NAME"]],
                      wet_df, on="cell_index", how="left")
    merged.to_csv(BIOME_AVG_CSV, index=False)
    log_message(f"Monthly aggregated data saved to {BIOME_AVG_CSV}")

    def monthly_avg(df):
        group = df.groupby(["CONTINENT", "BIOME_NAME", "month"])["wet_area"].sum().reset_index()
        avg = group.groupby(["CONTINENT", "BIOME_NAME", "month"])["wet_area"].mean().reset_index()
        return avg

    monthly_avg1 = monthly_avg(merged[merged["year"].between(1980, 1999)])
    monthly_avg2 = monthly_avg(merged[merged["year"].between(2000, 2019)])
    log_message("Monthly aggregation complete for both periods.")
    return monthly_avg1, monthly_avg2

# ----------------------------
# Compute monthly differences between periods
# ----------------------------
def compute_monthly_diff(monthly_avg1, monthly_avg2):
    log_message("Computing monthly differences between periods...")
    diff_df = pd.merge(monthly_avg1, monthly_avg2, on=["CONTINENT", "BIOME_NAME", "month"],
                       suffixes=("_1980_1999", "_2000_2019"), how="outer").fillna(0)
    diff_df["diff_abs"] = diff_df["wet_area_2000_2019"] - diff_df["wet_area_1980_1999"]
    diff_df["diff_pct"] = np.where(diff_df["wet_area_1980_1999"] > 0,
                                   diff_df["diff_abs"]/diff_df["wet_area_1980_1999"]*100,
                                   np.nan)
    log_message("Monthly differences computed.")
    return diff_df

# ----------------------------
# Compute spatial trend maps
# ----------------------------
def compute_spatial_trend(ds, period1, period2):
    log_message(f"Computing spatial trend maps for periods: {period1[0]}-{period1[1]} vs {period2[0]}-{period2[1]}...")
    def avg_wet_area(ds_sub):
        lats = ds_sub["lat"].values
        lons = ds_sub["lon"].values
        dlat = np.abs(lats[1]-lats[0])
        dlon = np.abs(lons[1]-lons[0])
        area_grid = np.empty((len(lats), len(lons)))
        for i, lat in enumerate(lats):
            area_grid[i, :] = cell_area(lat, dlat, dlon)
        wet_area = ds_sub[VAR_NAME].data * area_grid
        return np.mean(wet_area, axis=0)
    ds_p1 = ds.sel(time=slice(f"{period1[0]}-01-01", f"{period1[1]}-12-31"))
    ds_p2 = ds.sel(time=slice(f"{period2[0]}-01-01", f"{period2[1]}-12-31"))
    area1 = avg_wet_area(ds_p1)
    area2 = avg_wet_area(ds_p2)
    diff = area2 - area1
    pct_change = np.where(area1 > 0, diff/area1*100, np.nan)
    log_message("Spatial trend maps computed.")
    return area1, area2, diff, pct_change

# ----------------------------
# Linear Trend Analysis (using linear regression)
# ----------------------------
def compute_linear_trend(time_vals, area_vals):
    X = time_vals.reshape(-1, 1)
    y = area_vals
    model = LinearRegression().fit(X, y)
    slope = model.coef_[0]
    intercept = model.intercept_
    r_squared = model.score(X, y)
    return slope, intercept, r_squared

def plot_linear_trend(time_vals, area_vals, slope, intercept, r_squared, title, output_file):
    plt.figure(figsize=(8,6))
    plt.scatter(time_vals, area_vals, color="blue", label="Data")
    plt.plot(time_vals, intercept + slope * time_vals, color="red", linewidth=2,
             label=f"Trend (slope={slope:.2f}, $R^2$={r_squared:.2f})")
    plt.xlabel("Month Number")
    plt.ylabel("Wet Area (km²)")
    plt.title(title)
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Linear trend plot saved to {output_file}")

# ----------------------------
# Plot multi-line time series for each continent (per period)
# ----------------------------
def plot_time_series_for_continent(monthly_avg_df, continent, period_label, output_file):
    plt.figure(figsize=(10,6))
    df = monthly_avg_df[monthly_avg_df["CONTINENT"]==continent]
    if df.empty:
        log_message(f"No data for {continent} in period {period_label}")
        return
    pivot = df.pivot(index="month", columns="BIOME_NAME", values="wet_area")
    for biome in pivot.columns:
        plt.plot(pivot.index, pivot[biome], marker="o", label=biome)
    plt.xlabel("Month")
    plt.ylabel("Average Wet Area (km²)")
    plt.title(f"{continent} - Monthly Average Wet Area ({period_label})")
    plt.xticks(np.arange(1,13))
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Time series plot for {continent} ({period_label}) saved to {output_file}")

# ----------------------------
# Plot multi-line time series for monthly differences
# ----------------------------
def plot_monthly_diff_for_continent(monthly_diff_df, continent, output_file_abs, output_file_pct):
    df = monthly_diff_df[monthly_diff_df["CONTINENT"]==continent]
    if df.empty:
        log_message(f"No difference data for {continent}")
        return
    pivot_abs = df.pivot(index="month", columns="BIOME_NAME", values="diff_abs")
    pivot_pct = df.pivot(index="month", columns="BIOME_NAME", values="diff_pct")
    # Plot absolute differences
    plt.figure(figsize=(10,6))
    for biome in pivot_abs.columns:
        plt.plot(pivot_abs.index, pivot_abs[biome], marker="o", label=biome)
    plt.xlabel("Month")
    plt.ylabel("Absolute Difference in Wet Area (km²)")
    plt.title(f"{continent} - Monthly Absolute Difference (2000-2019 minus 1980-1999)")
    plt.xticks(np.arange(1,13))
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_file_abs, dpi=300)
    plt.close()
    log_message(f"Monthly absolute difference plot for {continent} saved to {output_file_abs}")
    # Plot percentage differences
    plt.figure(figsize=(10,6))
    for biome in pivot_pct.columns:
        plt.plot(pivot_pct.index, pivot_pct[biome], marker="o", label=biome)
    plt.xlabel("Month")
    plt.ylabel("Percentage Difference (%)")
    plt.title(f"{continent} - Monthly % Difference (2000-2019 vs 1980-1999)")
    plt.xticks(np.arange(1,13))
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_file_pct, dpi=300)
    plt.close()
    log_message(f"Monthly percentage difference plot for {continent} saved to {output_file_pct}")

# ----------------------------
# Plot spatial maps using pcolormesh
# ----------------------------
def plot_spatial_map(lons, lats, data, title, cmap, vmin, vmax, output_file):
    plt.figure(figsize=(10,8))
    X, Y = np.meshgrid(lons, lats)
    plt.pcolormesh(X, Y, data, cmap=cmap, vmin=vmin, vmax=vmax)
    plt.colorbar(label="Value")
    plt.title(title)
    plt.xlabel("Longitude")
    plt.ylabel("Latitude")
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Spatial map saved to {output_file}")

# ----------------------------
# Plot boxplots for wet area distribution by biome (per continent)
# ----------------------------
def plot_boxplot_area(grid, output_file):
    # grid should have 'CONTINENT', 'BIOME_NAME', and 'wet_area'
    continents = grid["CONTINENT"].unique()
    n = len(continents)
    fig, axs = plt.subplots(n, 1, figsize=(10, 4*n), sharex=True)
    if n == 1:
        axs = [axs]
    for ax, cont in zip(axs, continents):
        df = grid[grid["CONTINENT"] == cont]
        biomes = sorted(df["BIOME_NAME"].dropna().unique())
        data = [df[df["BIOME_NAME"] == b]["wet_area"].values for b in biomes]
        ax.boxplot(data, labels=biomes, showfliers=False)
        ax.set_title(f"{cont} - Wet Area Distribution by Biome")
        ax.set_ylabel("Wet Area (km²)")
    plt.xlabel("Biome")
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Boxplot of wet area by biome saved to {output_file}")

# ----------------------------
# Plot scatter plot comparing aggregated changes between periods
# ----------------------------
def plot_scatter_changes(agg1, agg2, output_file):
    merged = pd.merge(agg1, agg2, on=["CONTINENT", "BIOME_NAME"], how="inner",
                      suffixes=("_1980_1999", "_2000_2019"))
    plt.figure(figsize=(8,6))
    plt.scatter(merged["wet_area_1980_1999"], merged["wet_area_2000_2019"], color="blue")
    xmin = merged["wet_area_1980_1999"].min()
    xmax = merged["wet_area_1980_1999"].max()
    plt.plot([xmin, xmax], [xmin, xmax], color="red", linestyle="--")
    plt.xlabel("Wet Area 1980-1999 (km²)")
    plt.ylabel("Wet Area 2000-2019 (km²)")
    plt.title("Scatter Plot of Wet Area Changes by Region")
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Scatter plot of wet area changes saved to {output_file}")

# ----------------------------
# Plot contour map for the difference map
# ----------------------------
def plot_contour_diff(lons, lats, diff, output_file):
    fig, ax = plt.subplots(figsize=(10,8))
    X, Y = np.meshgrid(lons, lats)
    levels = np.linspace(-np.nanmax(np.abs(diff)), np.nanmax(np.abs(diff)), 21)
    cont = ax.contourf(X, Y, diff, levels=levels, cmap="bwr")
    plt.colorbar(cont, ax=ax, label="Difference (km²)")
    ax.set_title("Contour Map of Wet Area Difference\n(2000-2019 minus 1980-1999)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
    plt.close()
    log_message(f"Contour map of wet area difference saved to {output_file}")

# ----------------------------
# Main processing function
# ----------------------------
def main():
    start_total = time.time()
    log_message("Starting analysis...")

    # Open NetCDF file and subset time (without decoding times to speed up)
    log_message("Opening NetCDF file and subsetting to 1980-2019...")
    ds_all = xr.open_dataset(NETCDF_FILE, decode_times=False)
    ds = ds_all.sel(time=slice("1980-01-01", "2019-12-31"))
    log_message(f"Dataset time range: {ds.time.values[0]} to {ds.time.values[-1]}")
    
    # If in TEST_MODE, process only a small subset by subsetting time, lat, and lon dimensions
    if TEST_MODE:
        ds = ds.isel(time=slice(0, 10), lat=slice(0, 100), lon=slice(0, 100))
        log_message("TEST_MODE enabled: limited time steps and spatial extent are used.")

    # Read and reproject continent shapefile
    log_message("Reading and reprojecting continent shapefile...")
    cont_gdf = gpd.read_file(CONTINENT_SHAPEFILE).to_crs("EPSG:6933")

    # Read biome shapefile (do not reproject) and list unique biomes
    log_message("Reading biome shapefile (no reprojection applied)...")
    biome_gdf = gpd.read_file(BIOME_SHAPEFILE)
    if biome_gdf.crs is None:
        log_message("Biome shapefile has no CRS; assuming EPSG:4326.")
        biome_gdf = biome_gdf.set_crs("EPSG:4326")
    unique_biomes = sorted(biome_gdf["BIOME_NAME"].unique())
    log_message(f"Unique biomes: {unique_biomes}")

    # Build grid cell centers and assign regions
    log_message("Building grid cell centers and assigning regions...")
    lats = ds["lat"].values
    lons = ds["lon"].values
    grid_regions = assign_cells_to_regions(lats, lons, CONTINENT_SHAPEFILE, BIOME_SHAPEFILE)
    grid_regions = grid_regions.dropna(subset=["CONTINENT"]).reset_index(drop=True)
    log_message(f"Assigned regions: {len(grid_regions)} grid cells remain after masking open ocean.")

    # Aggregate monthly wet area by (CONTINENT, BIOME_NAME)
    monthly_avg1, monthly_avg2 = aggregate_monthly_area(ds, grid_regions)

    # Compute monthly differences between periods
    monthly_diff = compute_monthly_diff(monthly_avg1, monthly_avg2)

    # Plot multi-line time series for each continent for each period and differences
    continents = sorted(monthly_avg1["CONTINENT"].unique())
    log_message(f"Plotting time series for continents: {continents}")
    for cont in continents:
        out1 = TIME_SERIES_PLOT_TEMPLATE.format(continent=cont, period="1980-1999")
        out2 = TIME_SERIES_PLOT_TEMPLATE.format(continent=cont, period="2000-2019")
        log_message(f"Plotting time series for {cont} (1980-1999)...")
        plot_time_series_for_continent(monthly_avg1, cont, "1980-1999", out1)
        log_message(f"Plotting time series for {cont} (2000-2019)...")
        plot_time_series_for_continent(monthly_avg2, cont, "2000-2019", out2)
        out_diff_abs = TIME_SERIES_DIFF_ABS_TEMPLATE.format(continent=cont)
        out_diff_pct = TIME_SERIES_DIFF_PCT_TEMPLATE.format(continent=cont)
        log_message(f"Plotting monthly differences for {cont}...")
        plot_monthly_diff_for_continent(monthly_diff, cont, out_diff_abs, out_diff_pct)

    # Compute spatial trend maps
    area1, area2, diff, pct_change = compute_spatial_trend(ds, (1980, 1999), (2000, 2019))
    log_message("Plotting spatial trend maps...")
    plot_spatial_map(lons, lats, area2, "Overall Average Wet Area (2000-2019)", cmap="YlGnBu",
                     vmin=np.nanmin(area2), vmax=np.nanmax(area2),
                     output_file=os.path.join(BASE_OUTPUT_DIR, "spatial_overall.png"))
    plot_spatial_map(lons, lats, diff, "Absolute Wet Area Difference (2000-2019 minus 1980-1999)", cmap="bwr",
                     vmin=np.nanmin(diff), vmax=np.nanmax(diff),
                     output_file=os.path.join(BASE_OUTPUT_DIR, "spatial_diff.png"))
    v = np.nanmax(np.abs(pct_change))
    plot_spatial_map(lons, lats, pct_change, "Percentage Change in Wet Area (2000-2019 vs 1980-1999)", cmap="bwr",
                     vmin=-v, vmax=v,
                     output_file=os.path.join(BASE_OUTPUT_DIR, "spatial_pct_change.png"))

    # Linear Trend Analysis for a sample region (using period 1 monthly averages)
    log_message("Performing linear trend analysis on a sample region (first period)...")
    sample = monthly_avg1.dropna(subset=["wet_area"])
    if not sample.empty:
        sample_group = sample.groupby(["CONTINENT", "BIOME_NAME"])
        sample_key = list(sample_group.groups.keys())[0]
        sample_df = sample_group.get_group(sample_key).sort_values("month")
        time_vals = sample_df["month"].values.astype(float)
        area_vals = sample_df["wet_area"].values
        slope, intercept, r2 = compute_linear_trend(time_vals, area_vals)
        log_message(f"Linear trend for {sample_key}: slope = {slope:.2f} km²/month, R² = {r2:.2f}")
        plot_linear_trend(time_vals, area_vals, slope, intercept, r2,
                          title=f"Linear Trend for {sample_key} (1980-1999)",
                          output_file=LINEAR_TREND_PLOT)
    else:
        log_message("No sample region available for linear trend analysis.")

    # Compute total wet area per region and calculate % of continent covered
    log_message("Computing total wet area per region...")
    def total_wet_area_by_region(df):
        return df.groupby(["CONTINENT", "BIOME_NAME"])["wet_area"].sum().reset_index()
    total_area1 = total_wet_area_by_region(monthly_avg1)
    total_area2 = total_wet_area_by_region(monthly_avg2)
    comp = pd.merge(total_area1, total_area2, on=["CONTINENT", "BIOME_NAME"], how="outer",
                    suffixes=("_1980_1999", "_2000_2019")).fillna(0)
    cont_areas = cont_gdf.set_index("CONTINENT")["geometry"].area / 1e6  # km²
    comp["pct_continent_1980_1999"] = comp.apply(lambda row: row["wet_area_1980_1999"] / cont_areas.get(row["CONTINENT"], np.nan)*100, axis=1)
    comp["pct_continent_2000_2019"] = comp.apply(lambda row: row["wet_area_2000_2019"] / cont_areas.get(row["CONTINENT"], np.nan)*100, axis=1)
    
    # Plot bar chart for each continent
    log_message("Plotting bar chart for total wet area by biome per continent...")
    continents_unique = comp["CONTINENT"].unique()
    fig, axs = plt.subplots(len(continents_unique), 1, figsize=(10, 4*len(continents_unique)), sharex=True)
    if len(continents_unique)==1:
        axs = [axs]
    for ax, cont in zip(axs, continents_unique):
        dfc = comp[comp["CONTINENT"]==cont]
        x = np.arange(len(dfc))
        width = 0.35
        ax.bar(x - width/2, dfc["wet_area_1980_1999"], width, label="1980-1999")
        ax.bar(x + width/2, dfc["wet_area_2000_2019"], width, label="2000-2019")
        ax.set_title(f"{cont} - Total Wet Area by Biome")
        ax.set_xticks(x)
        ax.set_xticklabels(dfc["BIOME_NAME"], rotation=45, ha="right")
        ax.set_ylabel("Total Wet Area (km²)")
        ax.legend()
    plt.xlabel("Biome")
    plt.tight_layout()
    plt.savefig(BAR_CHART_PLOT, dpi=300)
    plt.close()
    log_message(f"Bar chart saved to {BAR_CHART_PLOT}")

    # Additional plots:

    # Boxplot: Distribution of wet area per grid cell by biome over continents.
    # Use one timmean file (e.g., 1980-2019) to assign wet area to each cell.
    _, _, wet_area_all = load_and_compute_area_map("/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-2019_numeric.nc")
    grid_regions["wet_area"] = wet_area_all.ravel()
    boxplot_file = os.path.join(BASE_OUTPUT_DIR, "wet_area_boxplot.png")
    plot_boxplot_area(grid_regions, boxplot_file)

    # Scatter Plot: Compare aggregated wet area between periods.
    scatter_file = os.path.join(BASE_OUTPUT_DIR, "wet_area_scatter.png")
    plot_scatter_changes(total_area1, total_area2, scatter_file)

    # Contour Map: Highlight regions with significant gains or losses.
    contour_file = os.path.join(BASE_OUTPUT_DIR, "wet_area_contour_diff.png")
    plot_contour_diff(lons, lats, diff, contour_file)

    log_message("Analysis complete.")
    total_elapsed = (time.time() - start_total) / 60
    log_message(f"Total processing time: {total_elapsed:.2f} minutes.")

if __name__ == "__main__":
    main()
