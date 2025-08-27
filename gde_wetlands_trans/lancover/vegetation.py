#!/usr/bin/env python3
import os
import glob
import re
import xarray as xr
import numpy as np
import affine
import rasterio.features
import geopandas as gpd
from shapely.geometry import shape
from tqdm import tqdm
from dask.diagnostics import ProgressBar

# ------------------------------
# User-defined input and output folders
# ------------------------------
input_folder = "/scratch-shared/otoo0001/data/vegetation_type"    # Folder with yearly netCDF files
output_folder = "/scratch-shared/otoo0001/data/vegetation_type/for_gde"  # Folder for outputs
os.makedirs(output_folder, exist_ok=True)
print(f"Input folder: {input_folder}")
print(f"Output folder: {output_folder}")

# ------------------------------
# File selection for years 2000-2019
# ------------------------------
file_pattern = os.path.join(input_folder, "*-20??-*.nc")
all_files = glob.glob(file_pattern)
print(f"Found {len(all_files)} files matching the pattern.")

# Filter files (assuming filenames contain "-P1Y-YYYY-")
files = []
year_pattern = re.compile(r".*-P1Y-(20\d\d)-")
for f in tqdm(all_files, desc="Filtering files"):
    m = year_pattern.search(f)
    if m:
        year = int(m.group(1))
        if 2000 <= year <= 2019:
            files.append(f)
files = sorted(files)
print(f"Using {len(files)} files for years 2000-2019.")
if not files:
    raise ValueError("No files for years 2000 to 2019 were found.")

# ------------------------------
# Open files as a single dataset with Dasking
# ------------------------------
print("Opening dataset with Dask chunking...")
ds = xr.open_mfdataset(files, combine='by_coords', chunks={'time': 1000})
print("Dataset opened.")

# (Optional) Print dataset variables
print("Dataset variables:")
for var in ds.data_vars:
    print(f" - {var}")

# ------------------------------
# Fast mode computation using np.bincount
# ------------------------------
def fast_mode_along_time(arr):
    # Remove NaNs
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return np.nan
    arr_int = arr.astype(np.int64)
    counts = np.bincount(arr_int)
    return np.argmax(counts)

print("Computing mode along time for lccs_class...")
lcc_mode = xr.apply_ufunc(
    fast_mode_along_time,
    ds.lccs_class,
    input_core_dims=[['time']],
    vectorize=True,
    dask='parallelized',
    output_dtypes=[ds.lccs_class.dtype],
    dask_gufunc_kwargs={'allow_rechunk': True}
)
lcc_mode = lcc_mode.rename("lcc_mode")
lcc_mode.attrs["long_name"] = "Dominant Land Cover Class (mode)"
lcc_mode.attrs["description"] = "Most frequent lccs_class value computed over 2000-2019"
print("Mode computation scheduled; computing now...")

with ProgressBar():
    lcc_mode = lcc_mode.compute()
print("Mode computation finished.")

# ------------------------------
# Save the mode field as a netCDF file (ncview friendly)
# ------------------------------
out_nc = os.path.join(output_folder, "lcc_class_mode_2000_2019.nc")
lcc_mode.to_netcdf(out_nc)
print(f"Saved netCDF: {out_nc}")

# ------------------------------
# Polygonize the mode field and save as a shapefile
# ------------------------------
print("Polygonizing the mode field...")

# Assume 1D coordinate arrays 'lat' and 'lon'
lat = lcc_mode.lat.values
lon = lcc_mode.lon.values

# Create an affine transform assuming regular grid spacing.
dx = (lon[-1] - lon[0]) / (len(lon) - 1)
if lat[0] > lat[-1]:
    dy = (lat[0] - lat[1])
    transform = affine.Affine(dx, 0, lon[0],
                              0, -dy, lat[0])
else:
    dy = (lat[1] - lat[0])
    transform = affine.Affine(dx, 0, lon[0],
                              0, dy, lat[0])

mode_array = lcc_mode.values
polygons = []
values = []
for geom, val in tqdm(rasterio.features.shapes(mode_array.astype(np.int32),
                                                 mask=None,
                                                 transform=transform),
                      desc="Polygonizing"):
    polygons.append(shape(geom))
    values.append(val)

gdf = gpd.GeoDataFrame({"lcc_mode": values}, geometry=polygons, crs="EPSG:4326")
out_shp = os.path.join(output_folder, "lcc_class_mode_2000_2019.shp")
gdf.to_file(out_shp)
print(f"Saved shapefile: {out_shp}")
