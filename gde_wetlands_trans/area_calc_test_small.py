# # import os
# # import xarray as xr
# # import geopandas as gpd
# # import rasterio.features
# # import affine
# # import numpy as np
# # import pandas as pd
# # from tqdm import tqdm
# # import cftime
# # from concurrent.futures import ThreadPoolExecutor

# # # File paths
# # BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"
# # CONTINENT_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/World_Continents.shp"
# # WET_GDE_FILE = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019bol/1960-2019_numeric.nc"
# # OUTPUT_FOLDER = "/scratch-shared/otoo0001/paper_2/wetland_area"
# # os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# # # Optional reclassification dictionary
# # reclass_map = {
# #     'Flooded Grasslands & Savannas': 'Grasslands',
# #     'Tropical & Subtropical Grasslands, Savannas & Shrublands': 'Grasslands',
# #     'Tropical & Subtropical Dry Broadleaf Forests': 'Dry Forests',
# #     'Tropical & Subtropical Coniferous Forests': 'Coniferous Forests',
# #     'N/A': 'Unknown'
# # }

# # print("Loading wetland data (with decode_times=False)...")
# # ds = xr.open_dataset(WET_GDE_FILE, decode_times=False)
# # print("Wetland data loaded.")

# # print("Decoding time coordinate manually...")
# # time_units = ds['time'].attrs.get('units')
# # time_calendar = ds['time'].attrs.get('calendar', 'standard')
# # if "months since" in time_units:
# #     base_date_str = time_units.split("months since")[-1].strip()
# #     base_date = pd.to_datetime(base_date_str)
# #     decoded_times = [base_date + pd.DateOffset(months=int(t)) for t in ds['time'].values]
# # else:
# #     decoded_times = cftime.num2date(ds['time'].values, units=time_units, calendar=time_calendar)
# # ds['time'] = pd.to_datetime(decoded_times)
# # print("Time coordinate decoded.")

# # ds = ds.sel(time=slice('1980-01-01', '2019-12-31'))
# # wet = ds['wetGDE_numeric']

# # print("Loading biome shapefile...")
# # biomes = gpd.read_file(BIOME_SHAPEFILE)
# # if biomes.crs is None or biomes.crs.to_string() != 'EPSG:4326':
# #     biomes = biomes.to_crs("EPSG:4326")
# # print("Biome CRS:", biomes.crs)
# # print("Unique biomes found:")
# # print(biomes['BIOME_NAME'].unique())

# # print("Loading continent shapefile...")
# # continents = gpd.read_file(CONTINENT_SHAPEFILE)
# # if continents.crs is None or continents.crs.to_string() != 'EPSG:4326':
# #     continents = continents.to_crs("EPSG:4326")
# # print("Continent CRS:", continents.crs)
# # print("Unique continents found:")
# # print(continents['CONTINENT'].unique())

# # # Define grid parameters
# # lats = ds['lat'].values
# # lons = ds['lon'].values
# # dx = lons[1] - lons[0]
# # dy = lats[1] - lats[0]
# # transform = affine.Affine(dx, 0, lons[0] - dx/2, 0, dy, lats[0] - dy/2)

# # print("Creating biome mask...")
# # biomes['biome_id'] = np.arange(1, len(biomes) + 1)
# # biome_shapes = ((geom, value) for geom, value in zip(biomes.geometry, biomes.biome_id))
# # biome_mask = rasterio.features.rasterize(
# #     shapes=biome_shapes,
# #     out_shape=(len(lats), len(lons)),
# #     transform=transform,
# #     fill=0,
# #     dtype=np.int32
# # )
# # biome_mask_da = xr.DataArray(biome_mask, coords={'lat': lats, 'lon': lons}, dims=['lat', 'lon'])
# # print("Biome mask created.")

# # print("Creating continent mask...")
# # continents['continent_id'] = np.arange(1, len(continents) + 1)
# # continent_shapes = ((geom, value) for geom, value in zip(continents.geometry, continents.continent_id))
# # continent_mask = rasterio.features.rasterize(
# #     shapes=continent_shapes,
# #     out_shape=(len(lats), len(lons)),
# #     transform=transform,
# #     fill=0,
# #     dtype=np.int32
# # )
# # continent_mask_da = xr.DataArray(continent_mask, coords={'lat': lats, 'lon': lons}, dims=['lat', 'lon'])
# # print("Continent mask created.")

# # # Precompute combined masks for each (biome_id, cont_id) combination
# # combined_masks = {}
# # for biome_id in np.unique(biome_mask):
# #     if biome_id == 0:
# #         continue
# #     biome_sel = (biome_mask_da == biome_id)
# #     for cont_id in np.unique(continent_mask):
# #         if cont_id == 0:
# #             continue
# #         continent_sel = (continent_mask_da == cont_id)
# #         combined_mask = (biome_sel & continent_sel).values  # NumPy boolean array
# #         combined_masks[(biome_id, cont_id)] = combined_mask

# # # List new combined biome names (after reclassification)
# # new_biomes = []
# # for (biome_id, cont_id), _ in combined_masks.items():
# #     orig_biome = biomes.loc[biomes.biome_id == biome_id, 'BIOME_NAME'].values[0]
# #     biome_name = reclass_map.get(orig_biome, orig_biome)
# #     continent_name = continents.loc[continents.continent_id == cont_id, 'CONTINENT'].values[0]
# #     combined_name = f"{biome_name} ({continent_name})"
# #     new_biomes.append(combined_name)
# # print("New combined biomes (biome per continent):")
# # for nb in np.unique(new_biomes):
# #     print(nb)

# # # The wetland data are already monthly.
# # wet_monthly = wet
# # cell_area = 1  # 1 km² per cell

# # def process_month(t):
# #     """Process one month: compute wetland area per combined (biome, continent) and save CSV."""
# #     try:
# #         wet_data = wet_monthly.sel(time=t)
# #         month_results = []
# #         for (biome_id, cont_id), mask_arr in combined_masks.items():
# #             # Use the precomputed combined mask (boolean NumPy array)
# #             wet_cells = wet_data.where(mask_arr, drop=True).sum().item()
# #             area = wet_cells * cell_area
# #             orig_biome = biomes.loc[biomes.biome_id == biome_id, 'BIOME_NAME'].values[0]
# #             biome_name = reclass_map.get(orig_biome, orig_biome)
# #             continent_name = continents.loc[continents.continent_id == cont_id, 'CONTINENT'].values[0]
# #             combined_name = f"{biome_name} ({continent_name})"
# #             month_results.append({
# #                 'time': pd.to_datetime(t),
# #                 'biome': combined_name,
# #                 'wetland_area_km2': area
# #             })
# #         df_month = pd.DataFrame(month_results)
# #         month_str = pd.to_datetime(t).strftime('%Y-%m')
# #         output_path = os.path.join(OUTPUT_FOLDER, f"wetland_area_by_continent_biome_{month_str}.csv")
# #         df_month.to_csv(output_path, index=False)
# #         print(f"Finished processing and saved month: {month_str}")
# #         return month_str
# #     except Exception as e:
# #         print(f"Error processing month {t}: {e}")
# #         return None

# # if __name__ == '__main__':
# #     time_steps = list(wet_monthly.time.values)
# #     print(f"Processing {len(time_steps)} months in parallel using threads...")
# #     from concurrent.futures import ThreadPoolExecutor
# #     with ThreadPoolExecutor() as executor:
# #         for _ in tqdm(executor.map(process_month, time_steps),
# #                       total=len(time_steps), desc="Processing months"):
# #             pass
# #     print("All monthly data processed and saved.")

# import os
# import xarray as xr
# import geopandas as gpd
# import rasterio.features
# import affine
# import numpy as np
# import pandas as pd
# from tqdm import tqdm
# import cftime

# # File paths
# BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"
# WET_GDE_FILE = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019bol/1960-2019_numeric.nc"
# OUTPUT_FOLDER = "/scratch-shared/otoo0001/paper_2/wetland_area"
# os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# # Optional reclassification dictionary
# reclass_map = {
#     'Flooded Grasslands & Savannas': 'Grasslands',
#     'Tropical & Subtropical Grasslands, Savannas & Shrublands': 'Grasslands',
#     'Tropical & Subtropical Dry Broadleaf Forests': 'Dry Forests',
#     'Tropical & Subtropical Coniferous Forests': 'Coniferous Forests',
#     'N/A': 'Unknown'
# }

# print("Loading wetland data (with decode_times=False)...")
# ds = xr.open_dataset(WET_GDE_FILE, decode_times=False)
# print("Wetland data loaded.")

# print("Decoding time coordinate manually...")
# time_units = ds['time'].attrs.get('units')
# time_calendar = ds['time'].attrs.get('calendar', 'standard')
# if "months since" in time_units:
#     base_date_str = time_units.split("months since")[-1].strip()
#     base_date = pd.to_datetime(base_date_str)
#     decoded_times = [base_date + pd.DateOffset(months=int(t)) for t in ds['time'].values]
# else:
#     decoded_times = cftime.num2date(ds['time'].values, units=time_units, calendar=time_calendar)
# ds['time'] = pd.to_datetime(decoded_times)
# print("Time coordinate decoded.")

# # Select our time range and set up wetland variable
# ds = ds.sel(time=slice('1980-01-01', '2019-12-31'))
# wet = ds['wetGDE_numeric']

# print("Loading biome shapefile...")
# biomes = gpd.read_file(BIOME_SHAPEFILE)
# print("Biome shapefile loaded.")
# if biomes.crs is None or biomes.crs.to_string() != 'EPSG:4326':
#     print("Reprojecting biome shapefile to EPSG:4326 (WGS84)...")
#     biomes = biomes.to_crs("EPSG:4326")
# print("Biome CRS:", biomes.crs)
# print("Unique biomes found:")
# print(biomes['BIOME_NAME'].unique())

# # Define grid parameters (assumes ds has 'lat' and 'lon' in WGS84)
# lats = ds['lat'].values
# lons = ds['lon'].values
# dx = lons[1] - lons[0]
# dy = lats[1] - lats[0]
# transform = affine.Affine(dx, 0, lons[0] - dx/2, 0, dy, lats[0] - dy/2)

# print("Creating biome mask...")
# biomes['biome_id'] = np.arange(1, len(biomes) + 1)
# shapes = ((geom, value) for geom, value in zip(biomes.geometry, biomes.biome_id))
# mask = rasterio.features.rasterize(
#     shapes=shapes,
#     out_shape=(len(lats), len(lons)),
#     transform=transform,
#     fill=0,
#     dtype=np.int32
# )
# # Wrap the mask in an xarray DataArray so that it aligns with the spatial dimensions
# mask_da = xr.DataArray(mask, coords={'lat': lats, 'lon': lons}, dims=['lat', 'lon'])
# print("Biome mask created.")

# # Set up dask chunking: process one month at a time
# ds = ds.chunk({'time': 1})
# wet = ds['wetGDE_numeric']  # Now wet is a dask array over time

# cell_area = 1  # each cell equals 1 km²

# def process_month(t):
#     """
#     Process one month: using the dask-chunked data, compute wetland area for each biome.
#     This function computes the sum over the spatial dimensions for the current month,
#     builds a small DataFrame, and saves it to CSV.
#     """
#     try:
#         # Select a single month (this loads only one time slice)
#         wet_data = wet.sel(time=t)
#         month_results = []
#         for biome_id in np.unique(mask):
#             if biome_id == 0:
#                 continue
#             # Create boolean mask for the current biome
#             biome_mask = mask_da == biome_id
#             # Compute wetland sum (this is a dask operation and will be computed on a small array)
#             wet_sum = wet_data.where(biome_mask, drop=True).sum(dim=["lat", "lon"]).compute()
#             area = wet_sum * cell_area
#             orig_biome = biomes.loc[biomes.biome_id == biome_id, 'BIOME_NAME'].values[0]
#             biome_name = reclass_map.get(orig_biome, orig_biome)
#             month_results.append({
#                 'time': pd.to_datetime(t),
#                 'biome': biome_name,
#                 'wetland_area_km2': area
#             })
#         df_month = pd.DataFrame(month_results)
#         month_str = pd.to_datetime(t).strftime('%Y-%m')
#         output_path = os.path.join(OUTPUT_FOLDER, f"wetland_area_by_biome_{month_str}.csv")
#         df_month.to_csv(output_path, index=False)
#         print(f"Finished processing and saved month: {month_str}")
#         return month_str
#     except Exception as e:
#         print(f"Error processing month {t}: {e}")
#         return None

# # Process months one by one using a simple for-loop with tqdm
# time_steps = list(wet['time'].values)
# print(f"Processing {len(time_steps)} months...")
# for t in tqdm(time_steps, desc="Processing months"):
#     process_month(t)

# print("All monthly data processed and saved.")

# #!/usr/bin/env python3
# import os
# import glob
# import xarray as xr
# import geopandas as gpd
# import rasterio.features
# import affine
# import numpy as np
# import pandas as pd
# from tqdm import tqdm
# import cftime

# # Folder paths and configuration
# MONTHLY_FOLDER = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/"
# BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"
# OUTPUT_FOLDER = "/scratch-shared/otoo0001/paper_2/wetland_area_new"
# os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# print("Loading biome shapefile...")
# biomes = gpd.read_file(BIOME_SHAPEFILE)
# if biomes.crs is None or biomes.crs.to_string() != 'EPSG:4326':
#     biomes = biomes.to_crs("EPSG:4326")
# print("Unique biomes:", biomes['BIOME_NAME'].unique())

# # Assign unique ID to each biome
# biomes["biome_id"] = np.arange(1, len(biomes) + 1)

# # Function to create a biome mask given lat-lon arrays and the biome GeoDataFrame
# def create_biome_mask(lats, lons, biomes_gdf):
#     dx = lons[1] - lons[0]
#     dy = lats[1] - lats[0]
#     transform = affine.Affine(dx, 0, lons[0] - dx/2, 0, dy, lats[0] - dy/2)
#     shapes = ((geom, value) for geom, value in zip(biomes_gdf.geometry, biomes_gdf.biome_id))
#     mask = rasterio.features.rasterize(
#         shapes=shapes,
#         out_shape=(len(lats), len(lons)),
#         transform=transform,
#         fill=0,
#         dtype=np.int32
#     )
#     return mask

# # Get list of monthly files (e.g., "1980-01.nc", "1980-02.nc", etc.)
# all_monthly_files = sorted(glob.glob(os.path.join(MONTHLY_FOLDER, "*.nc")))
# # Filter files from 1980 onward (assuming filenames start with the year)
# monthly_files = [f for f in all_monthly_files if os.path.basename(f)[:4] >= "1980"]
# if not monthly_files:
#     raise ValueError("No monthly files found from 1980 onward!")

# print(f"Found {len(monthly_files)} monthly files from 1980 onward.")

# # Precompute grid coordinates and biome mask using the first monthly file (with decode_times=False)
# print("Precomputing biome mask from first file...")
# ds0 = xr.open_dataset(monthly_files[0], decode_times=False)
# lats = ds0["lat"].values
# lons = ds0["lon"].values
# ds0.close()
# mask = create_biome_mask(lats, lons, biomes)
# mask_da = xr.DataArray(mask, coords={"lat": lats, "lon": lons}, dims=["lat", "lon"])
# unique_biomes = np.unique(mask)
# unique_biomes = unique_biomes[unique_biomes != 0]
# print(f"Biome mask created with {len(unique_biomes)} unique biomes.")

# csv_paths = []

# print(f"Processing {len(monthly_files)} monthly files...")
# for fpath in tqdm(monthly_files, desc="Processing months"):
#     try:
#         # Open dataset with decode_times=False to manually decode time
#         ds = xr.open_dataset(fpath, decode_times=False)
        
#         # Try to decode time using cftime.num2date.
#         try:
#             time_units = ds["time"].attrs.get("units")
#             time_calendar = ds["time"].attrs.get("calendar", "standard")
#             # Log which calendar is being used.
#             print(f"Using calendar '{time_calendar}' for file {fpath}")
#             decoded_times = cftime.num2date(ds["time"].values, units=time_units, calendar=time_calendar)
#             ds["time"] = pd.to_datetime(decoded_times, errors='coerce')
#         except Exception as e:
#             print(f"Error decoding time for file {fpath} with calendar '{time_calendar}': {e}.")
#             # Extract time from the filename (assuming format YYYY-MM.nc)
#             base = os.path.basename(fpath)
#             try:
#                 year_month = base.split(".")[0]  # e.g., "1982-07"
#                 time_val = pd.to_datetime(year_month + "-01")
#                 ds["time"] = pd.to_datetime([time_val])
#                 print(f"Extracted time {time_val} from filename {base}.")
#             except Exception as ex:
#                 print(f"Error extracting time from filename {base}: {ex}. Skipping this file.")
#                 ds.close()
#                 continue
        
#         # Use the first time value from the dataset as the monthly time
#         time_val = pd.to_datetime(ds["time"].values[0])
        
#         # Extract wetGDE variable (adjust variable name if needed)
#         wet = ds["wetGDE"]
        
#         # Assume wet data is 2D (lat, lon)
#         results = []
#         for biome_id in unique_biomes:
#             biome_mask = (mask_da == biome_id)
#             wet_sum = wet.where(biome_mask, drop=True).sum().item()
#             # Skip if no area (or zero)
#             if wet_sum is None or wet_sum == 0:
#                 continue
#             area_km2 = wet_sum  # Assumes each cell is 1 km²
#             biome_name = biomes.loc[biomes.biome_id == biome_id, "BIOME_NAME"].values[0]
#             results.append({
#                 "time": time_val,
#                 "biome": biome_name,
#                 "wetland_area_km2": area_km2
#             })
        
#         if not results:
#             print(f"No nonzero wetland area found for {time_val.strftime('%Y-%m')}. Skipping saving.")
#             ds.close()
#             continue

#         df_month = pd.DataFrame(results)
#         month_str = time_val.strftime("%Y-%m")
#         out_csv = os.path.join(OUTPUT_FOLDER, f"wetland_area_by_biome_{month_str}.csv")
#         df_month.to_csv(out_csv, index=False)
#         csv_paths.append(out_csv)
#         print(f"Processed and saved {month_str} to {out_csv}.")
#         ds.close()
#     except Exception as e:
#         print(f"Error processing {fpath}: {e}")

# # Merge all monthly CSVs into one final CSV
# if csv_paths:
#     merged_csv = os.path.join(OUTPUT_FOLDER, "all_months_wetland_area_by_biome.csv")
#     all_dfs = [pd.read_csv(csv_path) for csv_path in csv_paths]
#     merged_df = pd.concat(all_dfs, ignore_index=True)
#     merged_df.to_csv(merged_csv, index=False)
#     print(f"Final merged CSV saved to {merged_csv}. Processed {len(csv_paths)} monthly files.")
# else:
#     print("No monthly CSV files were generated.")
#!/usr/bin/env python3
import os
import glob
import re
import xarray as xr
import geopandas as gpd
import rasterio.features
import affine
import numpy as np
import pandas as pd
import cftime
import matplotlib.pyplot as plt
from tqdm import tqdm

# ------------------------------
# Configuration and File Paths
# ------------------------------
# Process files from 1980 onward
MONTHLY_FOLDER = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/"
BIOME_SHAPEFILE = "/gpfs/scratch1/shared/otoo0001/data/shapefiles/ecozones/Ecoregions2017.shp"
OUTPUT_FOLDER = "/scratch-shared/otoo0001/paper_2/wetland_area_new"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Output files for results and plots
AGG_RESULTS_TXT = os.path.join(OUTPUT_FOLDER, "wetland_area_by_biome_aggregated.txt")
SPATIAL_PLOT_FIRST = os.path.join(OUTPUT_FOLDER, "spatial_ratio_first.png")
SPATIAL_PLOT_LAST = os.path.join(OUTPUT_FOLDER, "spatial_ratio_last.png")
BAR_PLOT = os.path.join(OUTPUT_FOLDER, "barplot_area_by_biome.png")

# ------------------------------
# Get list of monthly files (only those from 1980 onward)
# ------------------------------
all_files = sorted(glob.glob(os.path.join(MONTHLY_FOLDER, "*.nc")))
files_from_1980 = [f for f in all_files if int(re.search(r'(\d{4})', os.path.basename(f)).group(1)) >= 1980]
if len(files_from_1980) < 2:
    raise ValueError("Need at least two files from 1980 onward to process.")
# Select the first and last file
files_to_process = [files_from_1980[0], files_from_1980[-1]]
print("Processing the following two files:")
for f in files_to_process:
    print(f)

# ------------------------------
# Load and prepare the biome shapefile and create biome mask
# ------------------------------
print("Loading biome shapefile...")
biomes = gpd.read_file(BIOME_SHAPEFILE)
if biomes.crs is None or biomes.crs.to_string() != 'EPSG:4326':
    biomes = biomes.to_crs("EPSG:4326")
print("Unique biomes:", biomes['BIOME_NAME'].unique())
# Assign a unique ID to each biome (integer starting at 1)
biomes["biome_id"] = np.arange(1, len(biomes) + 1)

def create_biome_mask(lats, lons, biomes_gdf):
    dx = lons[1] - lons[0]
    dy = lats[1] - lats[0]
    transform = affine.Affine(dx, 0, lons[0] - dx/2, 0, dy, lats[0] - dy/2)
    shapes = ((geom, value) for geom, value in zip(biomes_gdf.geometry, biomes_gdf.biome_id))
    mask = rasterio.features.rasterize(
        shapes=shapes,
        out_shape=(len(lats), len(lons)),
        transform=transform,
        fill=0,
        dtype=np.int32
    )
    return mask

# Precompute grid coordinates and biome mask from the first file
print("Precomputing biome mask from first file...")
ds0 = xr.open_dataset(files_to_process[0], decode_times=False)
lats = ds0["lat"].values
lons = ds0["lon"].values
ds0.close()
mask = create_biome_mask(lats, lons, biomes)
mask_da = xr.DataArray(mask, coords={"lat": lats, "lon": lons}, dims=["lat", "lon"])
unique_biome_ids = np.unique(mask)
unique_biome_ids = unique_biome_ids[unique_biome_ids != 0]
print(f"Biome mask created with {len(unique_biome_ids)} unique biomes.")

# ------------------------------
# Helper: Extract time string from filename
# ------------------------------
def extract_time_from_filename(fpath):
    basename = os.path.basename(fpath)
    m = re.search(r'(\d{4}-\d{2})', basename)
    if m:
        return m.group(1)
    else:
        return "UnknownTime"

# ------------------------------
# Helper: Open a file and decode time (if error, use filename)
# ------------------------------
def open_dataset_with_time(fpath):
    try:
        ds = xr.open_dataset(fpath, decode_times=False)
        time_units = ds["time"].attrs.get("units")
        time_calendar = ds["time"].attrs.get("calendar", "standard")
        # If calendar is not '360_day', override it if needed
        if "months since" in time_units and time_calendar != "360_day":
            print(f"Overriding calendar from {time_calendar} to '360_day' for file {fpath}")
            time_calendar = "360_day"
        decoded_times = cftime.num2date(ds["time"].values, units=time_units, calendar=time_calendar)
        ds["time"] = pd.to_datetime(decoded_times, errors='coerce')
        time_val = ds["time"].values[0]
        if pd.isnull(time_val):
            time_str = extract_time_from_filename(fpath)
        else:
            time_str = pd.to_datetime(time_val).strftime("%Y-%m")
        return ds, time_str
    except Exception as e:
        print(f"Error decoding time for file {fpath}: {e}. Using filename.")
        time_str = extract_time_from_filename(fpath)
        ds = xr.open_dataset(fpath, decode_times=False)
        return ds, time_str

# ------------------------------
# Function: Compute spatial ratio map
#   For each grid cell, compute ratio = wetGDE(cell) / (sum of wetGDE over that cell's biome)
# ------------------------------
def compute_spatial_ratio(ds, mask_array):
    # Extract wetGDE variable
    wet = ds["wetGDE"]
    # Ensure wet is 2D (if it has a singleton time dimension, squeeze it)
    if len(wet.dims) == 3 and "time" in wet.dims and wet.sizes["time"] == 1:
        wet = wet.squeeze("time")
    elif len(wet.dims) != 2:
        raise ValueError(f"wetGDE variable is not 2D; dims: {wet.dims}")
    wet_np = wet.values  # shape (n_lat, n_lon)
    ratio = np.empty_like(wet_np, dtype=float)
    # Compute total wetGDE per biome using vectorized bincount
    flat_mask = mask_array.flatten()
    flat_wet = wet_np.flatten()
    # Ensure the bin count has length = max(mask)+1 so that index 0 corresponds to background
    totals = np.bincount(flat_mask, weights=flat_wet, minlength=flat_mask.max()+1)
    # For each cell, ratio = cell value / totals[biome_id]
    for biome in np.unique(mask_array):
        if biome == 0:
            # Background (ocean) – set ratio to nan or 0
            ratio[mask_array == 0] = np.nan
        else:
            total = totals[biome]
            if total != 0:
                ratio[mask_array == biome] = wet_np[mask_array == biome] / total
            else:
                ratio[mask_array == biome] = np.nan
    return ratio

# ------------------------------
# Process the two files and collect per-biome area data
# ------------------------------
results = []
spatial_maps = {}  # Will hold spatial ratio maps keyed by time string

for fpath in files_to_process:
    print(f"Processing file: {fpath}")
    try:
        ds, time_str = open_dataset_with_time(fpath)
        try:
            wet = ds["wetGDE"]
            # Check dimensions; if not 2D (or 3D with singleton time), skip file.
            if (len(wet.dims) == 3 and "time" in wet.dims and wet.sizes["time"] == 1) or (len(wet.dims) == 2):
                # Compute spatial ratio map
                ratio = compute_spatial_ratio(ds, mask)
                spatial_maps[time_str] = ratio
                # Now, compute total wetland area per biome using vectorized method.
                # For each biome, sum the wetGDE values in that biome.
                flat_mask = mask.flatten()
                flat_wet = wet.squeeze("time").values.flatten() if "time" in wet.dims else wet.values.flatten()
                area_sums = np.bincount(flat_mask, weights=flat_wet, minlength=flat_mask.max()+1)
                # Loop over biome IDs (skip background 0)
                for biome_id in np.unique(mask):
                    if biome_id == 0:
                        continue
                    wet_area = area_sums[biome_id]
                    if wet_area is None or wet_area == 0:
                        continue
                    biome_name = biomes.loc[biomes.biome_id == biome_id, "BIOME_NAME"].values[0]
                    results.append({
                        "File": os.path.basename(fpath),
                        "Time": time_str,
                        "Biome": biome_name,
                        "WetlandArea_km2": wet_area
                    })
                print(f"Processed {time_str} successfully.")
            else:
                print(f"Warning: wetGDE variable in {fpath} is not 2D. Skipping this file.")
        except Exception as e:
            print(f"Error processing wetGDE in file {fpath}: {e}")
        ds.close()
    except Exception as e:
        print(f"Error processing file {fpath}: {e}")

# Save individual results if any
if results:
    results_df = pd.DataFrame(results)
    results_df = results_df.sort_values(["File", "Biome"])
    agg_results_path = os.path.join(OUTPUT_FOLDER, "wetland_area_by_biome_first_last.txt")
    results_df.to_csv(agg_results_path, sep="\t", index=False)
    print(f"Saved individual file results to {agg_results_path}")
else:
    print("No results to save for individual files.")

# ------------------------------
# Aggregate results by biome (summing areas over the two files)
# ------------------------------
if results:
    aggregated = results_df.groupby("Biome")["WetlandArea_km2"].sum().reset_index()
    agg_bar_path = os.path.join(OUTPUT_FOLDER, "wetland_area_by_biome_aggregated.txt")
    aggregated.to_csv(agg_bar_path, sep="\t", index=False)
    print(f"Saved aggregated results by biome to {agg_bar_path}")
else:
    print("No aggregated results to save.")

# ------------------------------
# Plot Spatial Ratio Maps (for first and last file)
# ------------------------------
if spatial_maps:
    for time_str, ratio in spatial_maps.items():
        plt.figure(figsize=(10, 8))
        plt.title(f"Spatial Ratio Map ({time_str})\n(Wetland area in cell / Total wetland area in biome)")
        # Use pcolormesh; note that lons and lats are from earlier; adjust if needed
        mesh = plt.pcolormesh(lons, lats, ratio, cmap="viridis", shading="auto")
        plt.xlabel("Longitude")
        plt.ylabel("Latitude")
        plt.colorbar(mesh, label="Wetland Ratio")
        # Save file based on time_str; assume first file and last file are processed
        out_file = os.path.join(OUTPUT_FOLDER, f"spatial_ratio_{time_str}.png")
        plt.savefig(out_file, dpi=300)
        plt.close()
        print(f"Saved spatial ratio plot for {time_str} to {out_file}")
else:
    print("No spatial maps to plot.")

# ------------------------------
# Plot Bar Plot of Aggregated Areas by Biome
# ------------------------------
if not aggregated.empty:
    plt.figure(figsize=(12, 6))
    # Create a bar plot with biome names on x-axis and area on y-axis
    plt.bar(aggregated["Biome"], aggregated["WetlandArea_km2"], color="skyblue")
    plt.xticks(rotation=45, ha="right")
    plt.ylabel("Total Wetland Area (km²)")
    plt.title("Aggregated Wetland Area by Biome (First and Last Month)")
    plt.tight_layout()
    plt.savefig(BAR_PLOT, dpi=300)
    plt.close()
    print(f"Saved bar plot to {BAR_PLOT}")
else:
    print("No aggregated data to plot.")
