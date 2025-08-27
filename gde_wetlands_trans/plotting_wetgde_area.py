# # # #!/usr/bin/env python3
# # # """
# # # Combined Spatial Difference and Additional Plots for GD Wetland Area

# # # Input files (timmean NetCDF):
# # #   - 1960-2019_timmean.nc
# # #   - 1980-1999_timmean.nc
# # #   - 1980-2019_timmean.nc
# # #   - 2000-2019_timmean.nc

# # # This script:
# # #   • Computes wet area per grid cell (GD wetland area) by multiplying the timmean
# # #     with cell area.
# # #   • Produces a combined figure:
# # #        Panel 1: 1980–1999 wet area map
# # #        Panel 2: 2000–2019 wet area map
# # #        Panel 3: Difference map (2000–2019 minus 1980–1999; negative indicates area lost)
# # #   • Assigns grid cells to continents and biomes (via shapefiles) and aggregates area.
# # #   • Creates additional plots:
# # #        – Boxplots for the distribution of wet area per biome (by continent)
# # #        – A scatter plot comparing aggregated wet area between periods
# # #        – A contour map of the difference.
# # # """

# # # import os, time, warnings, numpy as np, pandas as pd, xarray as xr
# # # import geopandas as gpd, matplotlib.pyplot as plt
# # # from shapely.geometry import Point
# # # from tqdm import tqdm

# # # warnings.filterwarnings("ignore", category=RuntimeWarning)
# # # warnings.filterwarnings("ignore", category=FutureWarning)

# # # # ----------------------------
# # # # Configuration
# # # # ----------------------------
# # # BASE_OUTPUT_DIR = "/scratch-shared/otoo0001/paper_2/wetgdes_output_plot/"
# # # os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)
# # # LOG_FILE = os.path.join(BASE_OUTPUT_DIR, "spatial_diff_log.txt")

# # # # Input timmean file paths
# # # FILE_1960_2019 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1960-2019_timmean.nc"
# # # FILE_1980_1999 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-1999_timmean.nc"
# # # FILE_1980_2019 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-2019_timmean.nc"
# # # FILE_2000_2019 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/2000-2019_timmean.nc"

# # # # Shapefiles for continent and biome
# # # CONTINENT_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/WB_countries_Admin0_10m/WB_countries_Admin0_10m.shp"
# # # BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"  # Attribute: "BIOME_NAME"

# # # # Variable name (GD wetland area timmean)
# # # VAR_NAME = "wetGDE"  # Adjust if needed

# # # # ----------------------------
# # # # Logging function
# # # # ----------------------------
# # # def log_message(msg):
# # #     current_time = time.strftime("%Y-%m-%d %H:%M:%S")
# # #     full_msg = f"{current_time} [INFO]: {msg}"
# # #     print(full_msg, flush=True)
# # #     with open(LOG_FILE, "a") as f:
# # #         f.write(full_msg + "\n")

# # # # ----------------------------
# # # # Compute grid cell area (km²)
# # # # ----------------------------
# # # def compute_cell_area(lat, dlat, dlon, R=6371.0):
# # #     lat_rad = np.deg2rad(lat)
# # #     dlat_rad = np.deg2rad(dlat)
# # #     dlon_rad = np.deg2rad(dlon)
# # #     return (R**2) * dlon_rad * (np.sin(lat_rad + dlat_rad/2) - np.sin(lat_rad - dlat_rad/2))

# # # # ----------------------------
# # # # Load a timmean file and compute wet area map
# # # # ----------------------------
# # # def load_and_compute_area_map(file_path):
# # #     ds = xr.open_dataset(file_path, decode_times=False)
# # #     lats = ds["lat"].values
# # #     lons = ds["lon"].values
# # #     dlat = np.abs(lats[1] - lats[0])
# # #     dlon = np.abs(lons[1] - lons[0])
# # #     area_grid = np.empty((len(lats), len(lons)))
# # #     for i, lat in enumerate(lats):
# # #         area_grid[i, :] = compute_cell_area(lat, dlat, dlon)
# # #     # If there's a time dimension, select the first timestep
# # #     data = ds[VAR_NAME].values
# # #     if data.ndim == 3:
# # #         data = data[0, :, :]
# # #     wet_area = data * area_grid
# # #     ds.close()
# # #     return lats, lons, wet_area

# # # # ----------------------------
# # # # Sequential function for grid-cell assignment
# # # # ----------------------------
# # # def assign_cells_to_regions(lats, lons, continent_shp, biome_shp, chunk_size=100):
# # #     log_message("Building grid cell centers in chunks and assigning regions (sequentially)...")
# # #     cont_gdf = gpd.read_file(continent_shp).to_crs("EPSG:6933")
# # #     biome_gdf = gpd.read_file(biome_shp)
# # #     if biome_gdf.crs is None:
# # #         log_message("Biome shapefile has no CRS; assuming EPSG:4326.")
# # #         biome_gdf = biome_gdf.set_crs("EPSG:4326")
# # #     chunks = []
# # #     ncols = len(lons)
# # #     total_rows = len(lats)
# # #     for start in tqdm(range(0, total_rows, chunk_size), desc="Processing chunks"):
# # #         end = min(start + chunk_size, total_rows)
# # #         sub_lats = lats[start:end]
# # #         lon_grid, lat_grid = np.meshgrid(lons, sub_lats, indexing="xy")
# # #         df_chunk = gpd.GeoDataFrame({
# # #             "geometry": gpd.points_from_xy(lon_grid.ravel(), lat_grid.ravel())
# # #         }, crs="EPSG:4326")
# # #         df_chunk["cell_index"] = np.arange(start * ncols, start * ncols + df_chunk.shape[0])
        
# # #         # Spatial join for continent
# # #         df_cont = df_chunk.to_crs("EPSG:6933")
# # #         joined_cont = gpd.sjoin(df_cont, cont_gdf[["CONTINENT", "geometry"]], how="left", predicate="within")
# # #         joined_cont = joined_cont.groupby(joined_cont.index).first().reindex(df_chunk.index)
# # #         df_chunk["CONTINENT"] = joined_cont["CONTINENT"].values
        
# # #         # Spatial join for biome
# # #         df_biome = df_chunk.to_crs(biome_gdf.crs)
# # #         joined_biome = gpd.sjoin(df_biome, biome_gdf[["BIOME_NAME", "geometry"]], how="left", predicate="within")
# # #         joined_biome = joined_biome.groupby(joined_biome.index).first().reindex(df_chunk.index)
# # #         df_chunk["BIOME_NAME"] = joined_biome["BIOME_NAME"].values
        
# # #         chunks.append(df_chunk)
# # #     grid_regions = pd.concat(chunks, ignore_index=True)
# # #     grid_regions = grid_regions.dropna(subset=["CONTINENT"]).reset_index(drop=True)
# # #     log_message(f"Grid-cell assignment complete: {len(grid_regions)} grid cells remain.")
# # #     return grid_regions

# # # # ----------------------------
# # # # Define aggregate_area_by_region
# # # # ----------------------------
# # # def aggregate_area_by_region(wet_area, grid, lats, lons):
# # #     wet_flat = wet_area.ravel()
# # #     grid["wet_area"] = wet_flat
# # #     agg = grid.groupby(["CONTINENT", "BIOME_NAME"])["wet_area"].sum().reset_index()
# # #     return agg

# # # # ----------------------------
# # # # Plotting functions (plots are displayed, not saved)
# # # # ----------------------------
# # # def plot_spatial_maps(lons, lats, area1, area2, diff, output_file):
# # #     fig, axs = plt.subplots(1, 3, figsize=(18, 6))
# # #     X, Y = np.meshgrid(lons, lats)
# # #     im1 = axs[0].pcolormesh(X, Y, area1, cmap="YlGnBu")
# # #     axs[0].set_title("1980-1999 Wet Area")
# # #     plt.colorbar(im1, ax=axs[0])
# # #     im2 = axs[1].pcolormesh(X, Y, area2, cmap="YlGnBu")
# # #     axs[1].set_title("2000-2019 Wet Area")
# # #     plt.colorbar(im2, ax=axs[1])
# # #     vmax = np.nanmax(np.abs(diff))
# # #     im3 = axs[2].pcolormesh(X, Y, diff, cmap="bwr", vmin=-vmax, vmax=vmax)
# # #     axs[2].set_title("Difference (2000-2019 minus 1980-1999)")
# # #     plt.colorbar(im3, ax=axs[2])
# # #     plt.tight_layout()
# # #     plt.show()
# # #     plt.close()
# # #     log_message("Combined spatial map displayed (not saved to disk).")

# # # def plot_bar_chart(agg1, agg2, output_file):
# # #     agg = pd.merge(agg1, agg2, on=["CONTINENT", "BIOME_NAME"], how="outer",
# # #                    suffixes=("_1980_1999", "_2000_2019")).fillna(0)
# # #     continents = agg["CONTINENT"].unique()
# # #     fig, axs = plt.subplots(len(continents), 1, figsize=(10, 4 * len(continents)), sharex=True)
# # #     if len(continents) == 1:
# # #         axs = [axs]
# # #     for ax, cont in zip(axs, continents):
# # #         df = agg[agg["CONTINENT"] == cont]
# # #         x = np.arange(len(df))
# # #         width = 0.35
# # #         ax.bar(x - width/2, df["wet_area_1980_1999"], width, label="1980-1999")
# # #         ax.bar(x + width/2, df["wet_area_2000_2019"], width, label="2000-2019")
# # #         ax.set_title(cont)
# # #         ax.set_xticks(x)
# # #         ax.set_xticklabels(df["BIOME_NAME"], rotation=45, ha="right")
# # #         ax.set_ylabel("Total Wet Area (km²)")
# # #         ax.legend()
# # #     plt.xlabel("Biome")
# # #     plt.tight_layout()
# # #     plt.show()
# # #     plt.close()
# # #     log_message("Bar chart displayed (not saved to disk).")

# # # def plot_boxplot_area(grid, output_file):
# # #     continents = grid["CONTINENT"].unique()
# # #     n = len(continents)
# # #     fig, axs = plt.subplots(n, 1, figsize=(10, 4*n), sharex=True)
# # #     if n == 1:
# # #         axs = [axs]
# # #     for ax, cont in zip(axs, continents):
# # #         df = grid[grid["CONTINENT"] == cont]
# # #         biomes = sorted(df["BIOME_NAME"].dropna().unique())
# # #         data = [df[df["BIOME_NAME"] == b]["wet_area"].values for b in biomes]
# # #         ax.boxplot(data, labels=biomes, showfliers=False)
# # #         ax.set_title(f"{cont} - Wet Area Distribution by Biome")
# # #         ax.set_ylabel("Wet Area (km²)")
# # #     plt.xlabel("Biome")
# # #     plt.tight_layout()
# # #     plt.show()
# # #     plt.close()
# # #     log_message("Boxplot of wet area by biome displayed (not saved to disk).")

# # # def plot_scatter_changes(agg1, agg2, output_file):
# # #     merged = pd.merge(agg1, agg2, on=["CONTINENT", "BIOME_NAME"], how="inner",
# # #                       suffixes=("_1980_1999", "_2000_2019"))
# # #     plt.figure(figsize=(8,6))
# # #     plt.scatter(merged["wet_area_1980_1999"], merged["wet_area_2000_2019"], color="blue")
# # #     xmin = merged["wet_area_1980_1999"].min()
# # #     xmax = merged["wet_area_1980_1999"].max()
# # #     plt.plot([xmin, xmax], [xmin, xmax], color="red", linestyle="--")
# # #     plt.xlabel("Wet Area 1980-1999 (km²)")
# # #     plt.ylabel("Wet Area 2000-2019 (km²)")
# # #     plt.title("Scatter Plot of Wet Area Changes by Region")
# # #     plt.tight_layout()
# # #     plt.show()
# # #     plt.close()
# # #     log_message("Scatter plot displayed (not saved to disk).")

# # # def plot_contour_diff(lons, lats, diff, output_file):
# # #     fig, ax = plt.subplots(figsize=(10,8))
# # #     X, Y = np.meshgrid(lons, lats)
# # #     levels = np.linspace(-np.nanmax(np.abs(diff)), np.nanmax(np.abs(diff)), 21)
# # #     cont = ax.contourf(X, Y, diff, levels=levels, cmap="bwr")
# # #     plt.colorbar(cont, ax=ax, label="Difference (km²)")
# # #     ax.set_title("Contour Map of Wet Area Difference\n(2000-2019 minus 1980-1999)")
# # #     ax.set_xlabel("Longitude")
# # #     ax.set_ylabel("Latitude")
# # #     plt.tight_layout()
# # #     plt.show()
# # #     plt.close()
# # #     log_message("Contour map displayed (not saved to disk).")

# # # # ----------------------------
# # # # Main processing function
# # # # ----------------------------
# # # def main():
# # #     start_total = time.time()
# # #     log_message("Process started at: " + time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_total)))
# # #     log_message("Starting GD wetland area analysis...")

# # #     # Open NetCDF file and subset time (only time is limited in test mode)
# # #     log_message("Opening NetCDF file and subsetting time to 1980-2019...")
# # #     ds_all = xr.open_dataset(FILE_1960_2019, decode_times=False)
# # #     ds = ds_all.sel(time=slice("1980-01-01", "2019-12-31"))
# # #     if TEST_MODE:
# # #         ds = ds.isel(time=slice(0, 10))
# # #         log_message("TEST_MODE enabled: limited time steps are used (full spatial extent retained).")
# # #     log_message(f"Dataset time range: {ds.time.values[0]} to {ds.time.values[-1]}")

# # #     # Read and reproject shapefiles; list unique biomes
# # #     log_message("Reading and reprojecting continent shapefile...")
# # #     cont_gdf = gpd.read_file(CONTINENT_SHAPEFILE).to_crs("EPSG:6933")
# # #     log_message("Reading biome shapefile (no reprojection applied)...")
# # #     biome_gdf = gpd.read_file(BIOME_SHAPEFILE)
# # #     if biome_gdf.crs is None:
# # #         log_message("Biome shapefile has no CRS; assuming EPSG:4326.")
# # #         biome_gdf = biome_gdf.set_crs("EPSG:4326")
# # #     unique_biomes = sorted(biome_gdf["BIOME_NAME"].unique())
# # #     log_message(f"Unique biomes: {unique_biomes}")

# # #     # Load full spatial grid from the NetCDF file (using full spatial extent)
# # #     log_message("Loading full spatial grid from NetCDF file...")
# # #     lats_full, lons_full, _ = load_and_compute_area_map(FILE_1980_2019)
# # #     grid_regions = assign_cells_to_regions(lats_full, lons_full, CONTINENT_SHAPEFILE, BIOME_SHAPEFILE)
# # #     grid_regions = grid_regions.dropna(subset=["CONTINENT"]).reset_index(drop=True)
# # #     log_message(f"Assigned regions: {len(grid_regions)} grid cells remain after masking open ocean.")

# # #     # Compute wet area maps for the two periods (climatological files; single timestep)
# # #     log_message("Computing wet area maps for two periods...")
# # #     _, _, area_1980_1999 = load_and_compute_area_map(FILE_1980_1999)
# # #     _, _, area_2000_2019 = load_and_compute_area_map(FILE_2000_2019)
# # #     diff_map = area_2000_2019 - area_1980_1999
# # #     log_message("Wet area maps computed.")

# # #     # Plot combined spatial maps
# # #     log_message("Displaying combined spatial maps...")
# # #     plot_spatial_maps(lons_full, lats_full, area_1980_1999, area_2000_2019, diff_map, "combined_spatial_diff.png")

# # #     # Aggregate area by region for each period
# # #     log_message("Aggregating wet area by region...")
# # #     agg_1980_1999 = aggregate_area_by_region(area_1980_1999, grid_regions.copy(), lats_full, lons_full)
# # #     agg_2000_2019 = aggregate_area_by_region(area_2000_2019, grid_regions.copy(), lats_full, lons_full)

# # #     # Plot bar chart of aggregated wet area by region
# # #     log_message("Displaying bar chart of aggregated wet area...")
# # #     plot_bar_chart(agg_1980_1999, agg_2000_2019, "biome_area_bar_chart.png")

# # #     # Additional plots:
# # #     # Boxplot: Distribution of wet area per grid cell by biome.
# # #     log_message("Displaying boxplot of wet area by biome...")
# # #     _, _, wet_area_full = load_and_compute_area_map(FILE_1980_2019)
# # #     grid_regions["wet_area"] = wet_area_full.ravel()
# # #     plot_boxplot_area(grid_regions, "wet_area_boxplot.png")

# # #     # Scatter plot: Compare aggregated changes between periods.
# # #     log_message("Displaying scatter plot comparing aggregated wet area...")
# # #     plot_scatter_changes(agg_1980_1999, agg_2000_2019, "wet_area_scatter.png")

# # #     # Contour map: Highlight regions with significant differences.
# # #     log_message("Displaying contour map of wet area difference...")
# # #     plot_contour_diff(lons_full, lats_full, diff_map, "wet_area_contour_diff.png")

# # #     end_total = time.time()
# # #     log_message("GD wetland area analysis complete.")
# # #     total_elapsed = (end_total - start_total) / 60
# # #     log_message(f"Total processing time: {total_elapsed:.2f} minutes.")

# # # if __name__ == "__main__":
# # #     main()


# # #!/usr/bin/env python3
# # """
# # Comparison of GD Wetland Area by Biome

# # Input file (timmean NetCDF):
# #   - e.g., 1980-1999_timmean.nc (choose one file)

# # This script:
# #   • Computes wet area per grid cell by multiplying the timmean (expected to be 0/1)
# #     with the grid cell area.
# #   • Reads a biome shapefile (with attribute "BIOME_NAME") and groups the geometries
# #     by biome (using a unary union).
# #   • For each biome, computes:
# #        - Total area (km²)
# #        - Wet area (km²) where wetGDE == 1
# #        - Percentage of wet area
# #   • Prints these per-biome statistics and writes them to a CSV log.
# #   • Produces a bar chart (comparing wet percentage per biome) and a choropleth map.
  
# # All major steps are logged.
# # """

# # import os, sys, time, warnings, numpy as np, pandas as pd, xarray as xr
# # import geopandas as gpd, matplotlib.pyplot as plt
# # from netCDF4 import Dataset
# # from shapely.vectorized import contains
# # import concurrent.futures
# # from tqdm import tqdm

# # warnings.filterwarnings("ignore", category=RuntimeWarning)
# # warnings.filterwarnings("ignore", category=FutureWarning)

# # # ----------------------------
# # # Configuration
# # # ----------------------------
# # BASE_OUTPUT_DIR = "/scratch-shared/otoo0001/paper_2/wetgdes_output_plot/"
# # os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)
# # LOG_CSV = os.path.join(BASE_OUTPUT_DIR, "biome_area_log.csv")

# # # Input file path (choose one for demonstration)
# # nc_file = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-1999_timmean.nc"

# # # Biome shapefile (must contain "BIOME_NAME")
# # BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"

# # # Variable name in NetCDF file
# # VAR_NAME = "wetGDE"  # Adjust if needed

# # # ----------------------------
# # # Logging helper: Write CSV log
# # # ----------------------------
# # def write_log(results_dict, output_csv):
# #     header = "BIOME_NAME,TotalArea_km2,WetArea_km2,Percentage\n"
# #     lines = [header]
# #     for biome in sorted(results_dict.keys()):
# #         res = results_dict[biome]
# #         line = f"{biome},{res['total_area']:.2f},{res['wet_area']:.2f},{res['percentage']:.2f}\n"
# #         lines.append(line)
# #     with open(output_csv, "w") as f:
# #         f.writelines(lines)
# #     print(f"Log saved to {output_csv}")

# # # ----------------------------
# # # Compute grid cell area (km²)
# # # ----------------------------
# # def cell_area(lat, dlat, dlon, R=6371.0):
# #     lat_rad = np.deg2rad(lat)
# #     dlat_rad = np.deg2rad(dlat)
# #     dlon_rad = np.deg2rad(dlon)
# #     return (R**2) * dlon_rad * (np.sin(lat_rad + dlat_rad/2) - np.sin(lat_rad - dlat_rad/2))

# # # ----------------------------
# # # Process per-biome statistics
# # # ----------------------------
# # def process_biome(biome, geom, area_grid, wet_mask, X, Y):
# #     # Create a mask for the biome using the provided geometry
# #     biome_mask = contains(geom, X, Y)
# #     tot_area = np.sum(area_grid[biome_mask])
# #     wet_area = np.sum(area_grid[wet_mask & biome_mask])
# #     perc = (wet_area / tot_area * 100) if tot_area > 0 else 0.0
# #     return (biome, tot_area, wet_area, perc, geom)

# # # ----------------------------
# # # Process a NetCDF file and compute per-biome stats
# # # ----------------------------
# # def process_file_by_biome(nc_file, var_name, shp_file):
# #     print(f"\nProcessing file: {nc_file}")
# #     try:
# #         ds = Dataset(nc_file)
# #     except Exception as e:
# #         print(f"Error opening {nc_file}: {e}")
# #         sys.exit(1)
# #     if var_name not in ds.variables:
# #         print(f"Variable '{var_name}' not found in {nc_file}")
# #         sys.exit(1)
# #     var_data = np.squeeze(ds.variables[var_name][:])
# #     if var_data.ndim != 2:
# #         print(f"Expected a 2D variable after squeezing, got shape {var_data.shape}")
# #         sys.exit(1)
# #     # Get 1D latitude and longitude
# #     if 'lat' in ds.variables:
# #         lats = ds.variables['lat'][:]
# #     elif 'latitude' in ds.variables:
# #         lats = ds.variables['latitude'][:]
# #     else:
# #         print("No latitude variable found.")
# #         sys.exit(1)
# #     if 'lon' in ds.variables:
# #         lons = ds.variables['lon'][:]
# #     elif 'longitude' in ds.variables:
# #         lons = ds.variables['longitude'][:]
# #     else:
# #         print("No longitude variable found.")
# #         sys.exit(1)
# #     if lats.ndim != 1 or lons.ndim != 1:
# #         print("This script supports only 1D latitude and longitude arrays.")
# #         sys.exit(1)
# #     if len(lats) < 2 or len(lons) < 2:
# #         print("Not enough grid points to determine resolution.")
# #         sys.exit(1)
# #     dlat = np.abs(lats[1] - lats[0])
# #     dlon = np.abs(lons[1] - lons[0])
# #     # Build area grid
# #     area_grid = np.empty((len(lats), len(lons)))
# #     for i, lat in enumerate(lats):
# #         area_grid[i, :] = cell_area(lat, dlat, dlon)
# #     # Wet mask: assuming wetGDE == 1 indicates a wet cell
# #     wet_mask = (var_data == 1)
# #     overall_wet_area = np.sum(area_grid[wet_mask])
# #     print(f"Overall wetGDE area: {overall_wet_area:.2f} km²")
# #     # Create meshgrid for cell centers
# #     X, Y = np.meshgrid(lons, lats)
    
# #     # Read biome shapefile and check for "BIOME_NAME"
# #     try:
# #         gdf = gpd.read_file(shp_file)
# #     except Exception as e:
# #         print(f"Error reading shapefile {shp_file}: {e}")
# #         sys.exit(1)
# #     if "BIOME_NAME" not in gdf.columns:
# #         print("Shapefile does not contain a 'BIOME_NAME' attribute.")
# #         sys.exit(1)
# #     # Group geometries by biome using unary union
# #     biome_geoms = {}
# #     for biome, group in gdf.groupby("BIOME_NAME"):
# #         union_geom = group.unary_union
# #         biome_geoms[biome] = union_geom

# #     # Compute statistics per biome in parallel
# #     biome_results = {}
# #     with concurrent.futures.ProcessPoolExecutor() as executor:
# #         futures = {executor.submit(process_biome, biome, geom, area_grid, wet_mask, X, Y): biome
# #                    for biome, geom in biome_geoms.items()}
# #         for future in concurrent.futures.as_completed(futures):
# #             biome, tot_area, wet_area, perc, geom = future.result()
# #             biome_results[biome] = {
# #                 "total_area": tot_area,
# #                 "wet_area": wet_area,
# #                 "percentage": perc,
# #                 "geometry": geom
# #             }
# #     ds.close()
# #     return {
# #         "biome_results": biome_results,
# #         "overall_wet_area": overall_wet_area,
# #         "lats": lats,
# #         "lons": lons,
# #         "area_grid": area_grid,
# #         "wet_mask": wet_mask,
# #         "gdf": gdf
# #     }

# # # ----------------------------
# # # Plotting: Bar Chart by Biome
# # # ----------------------------
# # def plot_bar_chart_biomes(biome_results, output_file):
# #     biomes = sorted(biome_results.keys())
# #     perc_values = [biome_results[b]["percentage"] for b in biomes]
# #     fig, ax = plt.subplots(figsize=(12, 6))
# #     x = np.arange(len(biomes))
# #     ax.bar(x, perc_values, color="skyblue")
# #     ax.set_xticks(x)
# #     ax.set_xticklabels(biomes, rotation=45, ha="right")
# #     ax.set_ylabel("WetGDE Percentage (%)")
# #     ax.set_title("WetGDE Percentage by Biome")
# #     plt.tight_layout()
# #     plt.savefig(output_file, dpi=300)
# #     plt.close()
# #     print(f"Bar chart saved to {output_file}")

# # # ----------------------------
# # # Plotting: Choropleth Map by Biome
# # # ----------------------------
# # def plot_choropleth_biomes(biome_results, output_file):
# #     records = []
# #     for biome, res in biome_results.items():
# #         records.append({
# #             "BIOME_NAME": biome,
# #             "percentage": res["percentage"],
# #             "geometry": res["geometry"]
# #         })
# #     gdf_biome = gpd.GeoDataFrame(records, crs="EPSG:4326")
# #     fig, ax = plt.subplots(1, 1, figsize=(10, 8))
# #     gdf_biome.plot(column="percentage", cmap="jet", legend=True, ax=ax,
# #                    legend_kwds={'label': "WetGDE Percentage (%)",
# #                                 'orientation': 'horizontal',
# #                                 'shrink': 0.6})
# #     ax.set_title("Choropleth Map of WetGDE Percentage by Biome")
# #     ax.set_axis_off()
# #     plt.tight_layout()
# #     plt.savefig(output_file, dpi=300, bbox_inches='tight')
# #     plt.close()
# #     print(f"Choropleth map saved to {output_file}")

# # # ----------------------------
# # # Main processing function
# # # ----------------------------
# # def main():
# #     start_total = time.time()
# #     print("Process started at:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_total)))
    
# #     results = process_file_by_biome(nc_file, VAR_NAME, BIOME_SHAPEFILE)
# #     biome_results = results["biome_results"]
    
# #     print("\nPer-biome statistics:")
# #     for biome, stats in sorted(biome_results.items()):
# #         print(f"{biome}: Total Area = {stats['total_area']:.2f} km², Wet Area = {stats['wet_area']:.2f} km², "
# #               f"Percentage = {stats['percentage']:.2f}%")
    
# #     # Write log CSV
# #     write_log(biome_results, LOG_CSV)
    
# #     # Plot bar chart and choropleth map
# #     bar_chart_file = os.path.join(BASE_OUTPUT_DIR, "biome_area_bar_chart.png")
# #     plot_bar_chart_biomes(biome_results, bar_chart_file)
    
# #     choropleth_file = os.path.join(BASE_OUTPUT_DIR, "biome_choropleth.png")
# #     plot_choropleth_biomes(biome_results, choropleth_file)
    
# #     end_total = time.time()
# #     print("Process complete. Total processing time: {:.2f} minutes.".format((end_total - start_total)/60))

# # if __name__ == "__main__":
# #     main()


# #!/usr/bin/env python3
# """
# Comparison of GD Wetland Area between Two Time Periods by Biome

# Input files (timmean NetCDF):
#   - Period 1: e.g., 1980-1999_timmean.nc
#   - Period 2: e.g., 2000-2019_timmean.nc

# This script:
#   • Computes wet area per grid cell (by multiplying the timmean with cell area)
#      for each period.
#   • Uses a biome shapefile (with attribute "BIOME_NAME") to assign each grid cell to a biome.
#   • Aggregates the wet area by biome for each period.
#   • Computes differences (and percentage differences) between Period 2 and Period 1.
#   • Prints and logs the per-biome statistics to a CSV file.
#   • Produces a comparison bar chart and a spatial difference map.
# """

# import os, sys, time, warnings, numpy as np, pandas as pd, xarray as xr
# import geopandas as gpd, matplotlib.pyplot as plt
# from netCDF4 import Dataset
# from shapely.vectorized import contains
# from tqdm import tqdm
# import concurrent.futures

# warnings.filterwarnings("ignore", category=RuntimeWarning)
# warnings.filterwarnings("ignore", category=FutureWarning)

# # ----------------------------
# # Configuration
# # ----------------------------
# BASE_OUTPUT_DIR = "/scratch-shared/otoo0001/paper_2/wetgdes_output_plot/"
# os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)
# LOG_CSV = os.path.join(BASE_OUTPUT_DIR, "biome_area_comparison_log.csv")

# # Input NetCDF files for two periods
# FILE_PERIOD1 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-1999_timmean.nc"
# FILE_PERIOD2 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/2000-2019_timmean.nc"

# # Biome shapefile (must contain "BIOME_NAME")
# BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"

# # Variable name in NetCDF files
# VAR_NAME = "wetGDE"  # Adjust if needed

# # For demonstration, we process Period 1 (change as needed)
# nc_file = FILE_PERIOD1

# # ----------------------------
# # Logging helper: Write CSV log
# # ----------------------------
# def write_log(results_dict, output_csv):
#     header = "BIOME_NAME,Period1_TotalArea_km2,Period1_WetArea_km2,Period1_Percentage,Period2_TotalArea_km2,Period2_WetArea_km2,Period2_Percentage,Diff_WetArea_km2,Diff_Percentage\n"
#     lines = [header]
#     for biome in sorted(results_dict.keys()):
#         res = results_dict[biome]
#         line = (f"{biome},{res['tot_area1']:.2f},{res['wet_area1']:.2f},{res['perc1']:.2f},"
#                 f"{res['tot_area2']:.2f},{res['wet_area2']:.2f},{res['perc2']:.2f},"
#                 f"{res['diff']:.2f},{res['diff_perc']:.2f}\n")
#         lines.append(line)
#     with open(output_csv, "w") as f:
#         f.writelines(lines)
#     print(f"Comparison log saved to {output_csv}")

# # ----------------------------
# # Compute grid cell area (km²)
# # ----------------------------
# def cell_area(lat, dlat, dlon, R=6371.0):
#     lat_rad = np.deg2rad(lat)
#     dlat_rad = np.deg2rad(dlat)
#     dlon_rad = np.deg2rad(dlon)
#     return (R**2) * dlon_rad * (np.sin(lat_rad + dlat_rad/2) - np.sin(lat_rad - dlat_rad/2))

# # ----------------------------
# # Load a timmean file and compute wet area map
# # ----------------------------
# def load_and_compute_area_map(file_path):
#     ds = xr.open_dataset(file_path, decode_times=False)
#     lats = ds["lat"].values
#     lons = ds["lon"].values
#     dlat = np.abs(lats[1] - lats[0])
#     dlon = np.abs(lons[1] - lons[0])
#     area_grid = np.empty((len(lats), len(lons)))
#     for i, lat in enumerate(lats):
#         area_grid[i, :] = cell_area(lat, dlat, dlon)
#     # If there's a time dimension, select the first timestep
#     data = ds[VAR_NAME].values
#     if data.ndim == 3:
#         data = data[0, :, :]
#     wet_area = data * area_grid
#     ds.close()
#     return lats, lons, wet_area, area_grid

# # ----------------------------
# # Process per-biome statistics
# # ----------------------------
# def process_biome(biome, geom, area_grid, wet_mask, X, Y):
#     # Create mask for the biome using vectorized contains
#     biome_mask = contains(geom, X, Y)
#     tot_area = np.sum(area_grid[biome_mask])
#     wet_area = np.sum(area_grid[wet_mask & biome_mask])
#     perc = (wet_area / tot_area * 100) if tot_area > 0 else 0.0
#     return (biome, tot_area, wet_area, perc, geom)

# # ----------------------------
# # Process a NetCDF file and compute per-biome stats
# # ----------------------------
# def process_file_by_biome(nc_file, var_name, shp_file):
#     print(f"\nProcessing file: {nc_file}")
#     try:
#         ds = Dataset(nc_file)
#     except Exception as e:
#         print(f"Error opening {nc_file}: {e}")
#         sys.exit(1)
#     if var_name not in ds.variables:
#         print(f"Variable '{var_name}' not found in {nc_file}")
#         sys.exit(1)
#     var_data = np.squeeze(ds.variables[var_name][:])
#     if var_data.ndim != 2:
#         print(f"Expected a 2D variable after squeezing, got shape {var_data.shape}")
#         sys.exit(1)
#     # Get 1D lat/lon arrays
#     if 'lat' in ds.variables:
#         lats = ds.variables['lat'][:]
#     elif 'latitude' in ds.variables:
#         lats = ds.variables['latitude'][:]
#     else:
#         print("No latitude variable found.")
#         sys.exit(1)
#     if 'lon' in ds.variables:
#         lons = ds.variables['lon'][:]
#     elif 'longitude' in ds.variables:
#         lons = ds.variables['longitude'][:]
#     else:
#         print("No longitude variable found.")
#         sys.exit(1)
#     if lats.ndim != 1 or lons.ndim != 1:
#         print("This script supports only 1D latitude and longitude arrays.")
#         sys.exit(1)
#     if len(lats) < 2 or len(lons) < 2:
#         print("Not enough grid points to determine resolution.")
#         sys.exit(1)
#     dlat = np.abs(lats[1] - lats[0])
#     dlon = np.abs(lons[1] - lons[0])
#     # Build area grid
#     area_grid = np.empty((len(lats), len(lons)))
#     for i, lat in enumerate(lats):
#         area_grid[i, :] = cell_area(lat, dlat, dlon)
#     # Create wet mask (assume wetGDE == 1 indicates wet)
#     wet_mask = (var_data == 1)
#     overall_wet_area = np.sum(area_grid[wet_mask])
#     print(f"Overall wetGDE area: {overall_wet_area:.2f} km²")
#     # Create meshgrid for cell centers
#     X, Y = np.meshgrid(lons, lats)
    
#     # Read biome shapefile and verify "BIOME_NAME" exists
#     try:
#         gdf = gpd.read_file(shp_file)
#     except Exception as e:
#         print(f"Error reading shapefile {shp_file}: {e}")
#         sys.exit(1)
#     if "BIOME_NAME" not in gdf.columns:
#         print("Shapefile does not contain a 'BIOME_NAME' attribute.")
#         sys.exit(1)
#     # Group geometries by biome (unary union)
#     biome_geoms = {}
#     for biome, group in gdf.groupby("BIOME_NAME"):
#         union_geom = group.unary_union
#         biome_geoms[biome] = union_geom

#     # Compute statistics per biome in parallel
#     biome_results = {}
#     with concurrent.futures.ProcessPoolExecutor() as executor:
#         futures = {executor.submit(process_biome, biome, geom, area_grid, wet_mask, X, Y): biome
#                    for biome, geom in biome_geoms.items()}
#         for future in concurrent.futures.as_completed(futures):
#             biome, tot_area, wet_area, perc, geom = future.result()
#             biome_results[biome] = {
#                 "total_area": tot_area,
#                 "wet_area": wet_area,
#                 "percentage": perc,
#                 "geometry": geom
#             }
#     ds.close()
#     return {
#         "biome_results": biome_results,
#         "overall_wet_area": overall_wet_area,
#         "lats": lats,
#         "lons": lons,
#         "area_grid": area_grid,
#         "wet_mask": wet_mask,
#         "gdf": gdf
#     }

# # ----------------------------
# # Plotting: Bar Chart by Biome
# # ----------------------------
# def plot_bar_chart_biomes(biome_results, output_file):
#     biomes = sorted(biome_results.keys())
#     perc_values = [biome_results[b]["percentage"] for b in biomes]
#     fig, ax = plt.subplots(figsize=(12, 6))
#     x = np.arange(len(biomes))
#     ax.bar(x, perc_values, color="skyblue")
#     ax.set_xticks(x)
#     ax.set_xticklabels(biomes, rotation=45, ha="right")
#     ax.set_ylabel("WetGDE Percentage (%)")
#     ax.set_title("WetGDE Percentage by Biome")
#     plt.tight_layout()
#     plt.savefig(output_file, dpi=300)
#     plt.close()
#     print(f"Bar chart saved to {output_file}")

# # ----------------------------
# # Plotting: Choropleth Map by Biome
# # ----------------------------
# def plot_choropleth_biomes(biome_results, output_file):
#     records = []
#     for biome, res in biome_results.items():
#         records.append({"BIOME_NAME": biome,
#                         "percentage": res["percentage"],
#                         "geometry": res["geometry"]})
#     gdf_biome = gpd.GeoDataFrame(records, crs="EPSG:4326")
#     fig, ax = plt.subplots(1, 1, figsize=(10, 8))
#     gdf_biome.plot(column="percentage", cmap="jet", legend=True, ax=ax,
#                    legend_kwds={'label': "WetGDE Percentage (%)",
#                                 'orientation': 'horizontal',
#                                 'shrink': 0.6})
#     ax.set_title("Choropleth Map of WetGDE Percentage by Biome")
#     ax.set_axis_off()
#     plt.tight_layout()
#     plt.savefig(output_file, dpi=300, bbox_inches='tight')
#     plt.close()
#     print(f"Choropleth map saved to {output_file}")

# # ----------------------------
# # Main processing function
# # ----------------------------
# def main():
#     start_total = time.time()
#     print("Process started at:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_total)))
    
#     results = process_file_by_biome(nc_file, VAR_NAME, BIOME_SHAPEFILE)
#     biome_results = results["biome_results"]
    
#     print("\nPer-biome statistics:")
#     for biome, stats in sorted(biome_results.items()):
#         print(f"{biome}: Total Area = {stats['total_area']:.2f} km², Wet Area = {stats['wet_area']:.2f} km², "
#               f"Percentage = {stats['percentage']:.2f}%")
    
#     # Write results to CSV log
#     write_log(biome_results, LOG_CSV)
    
#     # Produce bar chart and choropleth map
#     bar_chart_file = os.path.join(BASE_OUTPUT_DIR, "biome_area_bar_chart.png")
#     plot_bar_chart_biomes(biome_results, bar_chart_file)
    
#     choropleth_file = os.path.join(BASE_OUTPUT_DIR, "biome_choropleth.png")
#     plot_choropleth_biomes(biome_results, choropleth_file)
    
#     end_total = time.time()
#     print("Process complete. Total processing time: {:.2f} minutes.".format((end_total - start_total)/60))

# if __name__ == "__main__":
#     main()

# #!/usr/bin/env python3
# """
# Comparison of GD Wetland Area between Two Time Periods by Biome

# Input files (timmean NetCDF):
#   - Period 1: e.g., 1980-1999_timmean.nc
#   - Period 2: e.g., 2000-2019_timmean.nc

# This script:
#   • Computes wet area per grid cell (by multiplying the timmean with cell area)
#      for each period.
#   • Uses a biome shapefile (with attribute "BIOME_NAME") to assign each grid cell to a biome.
#   • Aggregates the wet area by biome for each period.
#   • Computes differences (and percentage differences) between Period 2 and Period 1.
#   • Prints and logs the per-biome statistics to a CSV file.
#   • Produces a comparison bar chart, a choropleth map, and a time difference plot.
# """

# import os, sys, time, warnings, numpy as np, pandas as pd, xarray as xr
# import geopandas as gpd, matplotlib.pyplot as plt
# from netCDF4 import Dataset
# from shapely.vectorized import contains
# from tqdm import tqdm
# import concurrent.futures

# warnings.filterwarnings("ignore", category=RuntimeWarning)
# warnings.filterwarnings("ignore", category=FutureWarning)

# # ----------------------------
# # Configuration
# # ----------------------------
# BASE_OUTPUT_DIR = "/scratch-shared/otoo0001/paper_2/wetgdes_output_plot/"
# os.makedirs(BASE_OUTPUT_DIR, exist_ok=True)
# LOG_CSV = os.path.join(BASE_OUTPUT_DIR, "biome_area_comparison_log.csv")

# # Input NetCDF files for two periods
# FILE_PERIOD1 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/1980-1999_timmean.nc"
# FILE_PERIOD2 = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019/2000-2019_timmean.nc"

# # Biome shapefile (must contain "BIOME_NAME")
# BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"

# # Variable name in NetCDF files
# VAR_NAME = "wetGDE"  # Adjust if needed

# # ----------------------------
# # Logging helper: Write CSV log
# # ----------------------------
# def write_log(results_dict, output_csv):
#     header = ("BIOME_NAME,Period1_TotalArea_km2,Period1_WetArea_km2,Period1_Percentage,"
#               "Period2_TotalArea_km2,Period2_WetArea_km2,Period2_Percentage,Diff_WetArea_km2,Diff_Percentage\n")
#     lines = [header]
#     for biome in sorted(results_dict.keys()):
#         res = results_dict[biome]
#         line = (f"{biome},{res['tot_area1']:.2f},{res['wet_area1']:.2f},{res['perc1']:.2f},"
#                 f"{res['tot_area2']:.2f},{res['wet_area2']:.2f},{res['perc2']:.2f},"
#                 f"{res['diff']:.2f},{res['diff_perc']:.2f}\n")
#         lines.append(line)
#     with open(output_csv, "w") as f:
#         f.writelines(lines)
#     print(f"Comparison log saved to {output_csv}")

# # ----------------------------
# # Compute grid cell area (km²)
# # ----------------------------
# def cell_area(lat, dlat, dlon, R=6371.0):
#     lat_rad = np.deg2rad(lat)
#     dlat_rad = np.deg2rad(dlat)
#     dlon_rad = np.deg2rad(dlon)
#     return (R**2) * dlon_rad * (np.sin(lat_rad + dlat_rad/2) - np.sin(lat_rad - dlat_rad/2))

# # ----------------------------
# # Load a timmean file and compute wet area map and area grid
# # ----------------------------
# def load_and_compute_area_map(file_path):
#     ds = xr.open_dataset(file_path, decode_times=False)
#     lats = ds["lat"].values
#     lons = ds["lon"].values
#     dlat = np.abs(lats[1] - lats[0])
#     dlon = np.abs(lons[1] - lons[0])
#     area_grid = np.empty((len(lats), len(lons)))
#     for i, lat in enumerate(lats):
#         area_grid[i, :] = cell_area(lat, dlat, dlon)
#     # If there's a time dimension, select the first timestep
#     data = ds[VAR_NAME].values
#     if data.ndim == 3:
#         data = data[0, :, :]
#     wet_area = data * area_grid
#     ds.close()
#     return lats, lons, wet_area, area_grid

# # ----------------------------
# # Process per-biome statistics (sequentially)
# # ----------------------------
# def process_biome(biome, geom, area_grid, wet_mask, X, Y):
#     biome_mask = contains(geom, X, Y)
#     tot_area = np.sum(area_grid[biome_mask])
#     wet_area = np.sum(area_grid[wet_mask & biome_mask])
#     perc = (wet_area / tot_area * 100) if tot_area > 0 else 0.0
#     return (biome, tot_area, wet_area, perc, geom)

# # ----------------------------
# # Process a NetCDF file for a given period and compute per-biome stats
# # ----------------------------
# def process_file_by_biome_period(nc_file, var_name, shp_file, time_slice):
#     print(f"\nProcessing file: {nc_file} for period {time_slice[0]} to {time_slice[1]}")
#     ds = xr.open_dataset(nc_file, decode_times=False)
#     ds_period = ds.sel(time=slice(time_slice[0], time_slice[1]))
#     ds_avg = ds_period.mean(dim="time")
#     lats = ds_avg["lat"].values
#     lons = ds_avg["lon"].values
#     dlat = np.abs(lats[1] - lats[0])
#     dlon = np.abs(lons[1] - lons[0])
#     area_grid = np.empty((len(lats), len(lons)))
#     for i, lat in enumerate(lats):
#         area_grid[i, :] = cell_area(lat, dlat, dlon)
#     data = ds_avg[VAR_NAME].values
#     wet_area = data * area_grid
#     # Create a wet mask (assuming values of 1 indicate wet; adjust threshold if needed)
#     wet_mask = (data == 1)
#     overall_wet_area = np.sum(area_grid[wet_mask])
#     print(f"Overall wetGDE area for period {time_slice[0]} to {time_slice[1]}: {overall_wet_area:.2f} km²")
#     X, Y = np.meshgrid(lons, lats)
#     try:
#         gdf = gpd.read_file(shp_file)
#     except Exception as e:
#         print(f"Error reading shapefile {shp_file}: {e}")
#         sys.exit(1)
#     if "BIOME_NAME" not in gdf.columns:
#         print("Shapefile does not contain a 'BIOME_NAME' attribute.")
#         sys.exit(1)
#     biome_geoms = {}
#     for biome, group in gdf.groupby("BIOME_NAME"):
#         union_geom = group.unary_union
#         biome_geoms[biome] = union_geom
#     biome_results = {}
#     for biome, geom in biome_geoms.items():
#         b, tot_area, wet_area_val, perc, geom = process_biome(biome, geom, area_grid, wet_mask, X, Y)
#         biome_results[b] = {
#             "total_area": tot_area,
#             "wet_area": wet_area_val,
#             "percentage": perc,
#             "geometry": geom
#         }
#     ds.close()
#     return {
#         "biome_results": biome_results,
#         "overall_wet_area": overall_wet_area,
#         "lats": lats,
#         "lons": lons,
#         "area_grid": area_grid,
#         "wet_mask": wet_mask,
#         "gdf": gdf
#     }

# # ----------------------------
# # Plotting: Bar Chart by Biome
# # ----------------------------
# def plot_bar_chart_biomes(biome_results, output_file):
#     biomes = sorted(biome_results.keys())
#     perc_values = [biome_results[b]["percentage"] for b in biomes]
#     fig, ax = plt.subplots(figsize=(12, 6))
#     x = np.arange(len(biomes))
#     ax.bar(x, perc_values, color="skyblue")
#     ax.set_xticks(x)
#     ax.set_xticklabels(biomes, rotation=45, ha="right")
#     ax.set_ylabel("WetGDE Percentage (%)")
#     ax.set_title("WetGDE Percentage by Biome")
#     plt.tight_layout()
#     plt.savefig(output_file, dpi=300)
#     plt.close()
#     print(f"Bar chart saved to {output_file}")

# # ----------------------------
# # Plotting: Choropleth Map by Biome
# # ----------------------------
# def plot_choropleth_biomes(biome_results, output_file):
#     records = []
#     for biome, res in biome_results.items():
#         if res["percentage"] > 0:
#             records.append({
#                 "BIOME_NAME": biome,
#                 "percentage": res["percentage"],
#                 "geometry": res["geometry"]
#             })
#     if not records:
#         print("No wet locations found to display in choropleth.")
#         return
#     gdf_biome = gpd.GeoDataFrame(records, crs="EPSG:4326")
#     fig, ax = plt.subplots(1, 1, figsize=(10, 8))
#     gdf_biome.plot(column="percentage", cmap="jet", legend=True, ax=ax,
#                    legend_kwds={'label': "WetGDE Percentage (%)",
#                                 'orientation': 'horizontal',
#                                 'shrink': 0.6})
#     ax.set_title("Choropleth Map of WetGDE Percentage by Biome")
#     ax.set_axis_off()
#     plt.tight_layout()
#     plt.savefig(output_file, dpi=300, bbox_inches='tight')
#     plt.close()
#     print(f"Choropleth map saved to {output_file}")

# # ----------------------------
# # Plotting: Time Difference Plot by Biome
# # ----------------------------
# def plot_time_difference(combined_results, output_file):
#     biomes = sorted([b for b in combined_results if combined_results[b]["perc1"] > 0 or combined_results[b]["perc2"] > 0])
#     diff_values = [combined_results[b]["diff"] for b in biomes]
#     diff_perc = [combined_results[b]["diff_perc"] for b in biomes]
    
#     x = np.arange(len(biomes))
#     width = 0.35
    
#     fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)
#     ax1.bar(x, diff_values, color="salmon")
#     ax1.set_ylabel("Difference in Wet Area (km²)")
#     ax1.set_title("Absolute Difference (Period2 - Period1)")
    
#     ax2.bar(x, diff_perc, color="lightgreen")
#     ax2.set_ylabel("Difference (%)")
#     ax2.set_title("Percentage Difference (Period2 - Period1)")
    
#     ax2.set_xticks(x)
#     ax2.set_xticklabels(biomes, rotation=45, ha="right")
#     plt.tight_layout()
#     plt.savefig(output_file, dpi=300)
#     plt.close()
#     print(f"Time difference plot saved to {output_file}")

# # ----------------------------
# # Main processing function
# # ----------------------------
# def main():
#     start_total = time.time()
#     print("Process started at:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start_total)))
    
#     # Define time periods for comparison
#     period1 = ("1980-01-01", "1999-12-31")
#     period2 = ("2000-01-01", "2019-12-31")
    
#     print("\nProcessing Period 1...")
#     results1 = process_file_by_biome_period(FILE_PERIOD1, VAR_NAME, BIOME_SHAPEFILE, period1)
#     print("\nProcessing Period 2...")
#     results2 = process_file_by_biome_period(FILE_PERIOD2, VAR_NAME, BIOME_SHAPEFILE, period2)
    
#     # Combine results by biome
#     combined_results = {}
#     biomes = set(results1["biome_results"].keys()) | set(results2["biome_results"].keys())
#     for biome in sorted(biomes):
#         res1 = results1["biome_results"].get(biome, {"total_area": 0, "wet_area": 0, "percentage": 0})
#         res2 = results2["biome_results"].get(biome, {"total_area": 0, "wet_area": 0, "percentage": 0})
#         diff = res2["wet_area"] - res1["wet_area"]
#         diff_perc = (diff / res1["wet_area"] * 100) if res1["wet_area"] > 0 else 0.0
#         combined_results[biome] = {
#             "tot_area1": res1["total_area"],
#             "wet_area1": res1["wet_area"],
#             "perc1": res1["percentage"],
#             "tot_area2": res2["total_area"],
#             "wet_area2": res2["wet_area"],
#             "perc2": res2["percentage"],
#             "diff": diff,
#             "diff_perc": diff_perc,
#             "geometry": res1.get("geometry", res2.get("geometry"))
#         }
    
#     print("\nPer-biome comparison statistics:")
#     for biome, stats in sorted(combined_results.items()):
#         print(f"{biome}: Period1 WetArea = {stats['wet_area1']:.2f} km², "
#               f"Period2 WetArea = {stats['wet_area2']:.2f} km², "
#               f"Difference = {stats['diff']:.2f} km², "
#               f"Difference % = {stats['diff_perc']:.2f}%")
    
#     # Write comparison log to CSV
#     write_log(combined_results, LOG_CSV)
    
#     # Visualization: Bar chart comparing wet percentages by biome for both periods
#     bar_chart_file = os.path.join(BASE_OUTPUT_DIR, "biome_area_bar_chart.png")
#     biomes_chart = sorted([b for b in combined_results if combined_results[b]["perc1"] > 0 or combined_results[b]["perc2"] > 0])
#     perc1 = [combined_results[b]["perc1"] for b in biomes_chart]
#     perc2 = [combined_results[b]["perc2"] for b in biomes_chart]
#     x = np.arange(len(biomes_chart))
#     width = 0.35
#     fig, ax = plt.subplots(figsize=(12, 6))
#     ax.bar(x - width/2, perc1, width, label="Period 1")
#     ax.bar(x + width/2, perc2, width, label="Period 2")
#     ax.set_xticks(x)
#     ax.set_xticklabels(biomes_chart, rotation=45, ha="right")
#     ax.set_ylabel("WetGDE Percentage (%)")
#     ax.set_title("Comparison of WetGDE Percentage by Biome")
#     ax.legend()
#     plt.tight_layout()
#     plt.savefig(bar_chart_file, dpi=300)
#     plt.close()
#     print(f"Comparison bar chart saved to {bar_chart_file}")
    
#     # Visualization: Choropleth map of differences (only biomes with nonzero difference)
#     records = []
#     for biome, stats in combined_results.items():
#         if stats["diff"] != 0:
#             records.append({
#                 "BIOME_NAME": biome,
#                 "difference": stats["diff"],
#                 "diff_perc": stats["diff_perc"],
#                 "geometry": stats["geometry"]
#             })
#     if records:
#         gdf_diff = gpd.GeoDataFrame(records, crs="EPSG:4326")
#         fig, ax = plt.subplots(1, 1, figsize=(10, 8))
#         gdf_diff.plot(column="difference", cmap="bwr", legend=True, ax=ax,
#                       legend_kwds={'label': "Difference in Wet Area (km²)",
#                                    'orientation': 'horizontal',
#                                    'shrink': 0.6})
#         ax.set_title("Choropleth Map of Wet Area Difference\n(Period 2 minus Period 1)")
#         ax.set_axis_off()
#         plt.tight_layout()
#         diff_map_file = os.path.join(BASE_OUTPUT_DIR, "biome_choropleth_difference.png")
#         plt.savefig(diff_map_file, dpi=300, bbox_inches='tight')
#         plt.close()
#         print(f"Choropleth map of differences saved to {diff_map_file}")
#     else:
#         print("No differences to display on choropleth map.")
    
#     # Visualization: Time Difference Plot
#     time_diff_file = os.path.join(BASE_OUTPUT_DIR, "biome_time_difference.png")
#     plot_time_difference(combined_results, time_diff_file)
    
#     end_total = time.time()
#     print("Process complete. Total processing time: {:.2f} minutes.".format((end_total - start_total)/60))

# if __name__ == "__main__":
#     main()


import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

# Create DataFrame
data = {
    "BIOME_NAME": [
        "Boreal Forests/Taiga", "Deserts & Xeric Shrublands", "Flooded Grasslands & Savannas",
        "Mangroves", "Mediterranean Forests, Woodlands & Scrub", "Montane Grasslands & Shrublands",
        "N/A", "Temperate Broadleaf & Mixed Forests", "Temperate Conifer Forests",
        "Temperate Grasslands, Savannas & Shrublands", "Tropical & Subtropical Coniferous Forests",
        "Tropical & Subtropical Dry Broadleaf Forests", "Tropical & Subtropical Grasslands, Savannas & Shrublands",
        "Tropical & Subtropical Moist Broadleaf Forests", "Tundra"
    ],
    "Period1_TotalArea_km2": [
        15316558.62, 26324655.54, 1153813.29, 332280.64, 3295932.63, 4872593.76,
        1844463.66, 12559641.17, 3761881.01, 10571651.82, 683059.07, 3878112.28,
        21391085.08, 19580192.33, 8443993.29
    ],
    "Period2_TotalArea_km2": [
        15316558.62, 26324655.54, 1153813.29, 332280.64, 3295932.63, 4872593.76,
        1844463.66, 12559641.17, 3761881.01, 10571651.82, 683059.07, 3878112.28,
        21391085.08, 19580192.33, 8443993.29
    ]
}
df = pd.DataFrame(data)

# Calculate rate of change
df["Rate_Change_Total"] = ((df["Period2_TotalArea_km2"] - df["Period1_TotalArea_km2"]) /
                           df["Period1_TotalArea_km2"]) * 100

# Create output folder
output_folder = "/scratch-shared/otoo0001/output_plots"
os.makedirs(output_folder, exist_ok=True)

# Plot 1: Total Areas per Biome
plt.figure(figsize=(12, 6))
x = np.arange(len(df["BIOME_NAME"]))
width = 0.35
plt.bar(x - width/2, df["Period1_TotalArea_km2"], width, label="Period 1")
plt.bar(x + width/2, df["Period2_TotalArea_km2"], width, label="Period 2")
plt.xlabel("Biome")
plt.ylabel("Total Area (km²)")
plt.title("Total Areas per Biome")
plt.xticks(x, df["BIOME_NAME"], rotation=45, ha="right")
plt.legend()
plt.tight_layout()
area_plot_path = os.path.join(output_folder, "areas_per_biome.png")
plt.savefig(area_plot_path)
plt.show()

# Plot 2: Rate of Change in Total Area per Biome
plt.figure(figsize=(12, 6))
plt.bar(x, df["Rate_Change_Total"], color="lightgreen")
plt.xlabel("Biome")
plt.ylabel("Rate of Change (%)")
plt.title("Rate of Change in Total Area per Biome")
plt.xticks(x, df["BIOME_NAME"], rotation=45, ha="right")
plt.tight_layout()
rate_plot_path = os.path.join(output_folder, "rate_of_change.png")
plt.savefig(rate_plot_path)
plt.show()
