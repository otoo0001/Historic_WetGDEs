import os
import numpy as np
import xarray as xr
import glob
import concurrent.futures
import traceback

# Directories
sat_area_dir = '/gpfs/scratch1/shared/otoo0001/data/paper_2/continent_sat_area_frac/output_monthly'
gw_depth_dir = '/gpfs/scratch1/shared/otoo0001/data/barry/historical_with_pump/merged/monthly_netcdf'
output_dir = '/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03'
tmp_dir = os.path.join(output_dir, 'tmp_files')

# Create output and tmp directories if they don't exist
os.makedirs(output_dir, exist_ok=True)
os.makedirs(tmp_dir, exist_ok=True)

# Process a specific year or "ALL" and test a specific month if desired
process_year = '1990'  # Set to 'ALL' to process all years
test_month = '199001'  # Set to 'ALL' to process all months

print("Starting file collection...")

# Collect and sort files into dictionaries keyed by date string.
sat_files = {}
gw_files = {}

# For sat files: filenames like "1960-01.nc" -> extract "196001"
for file in glob.glob(os.path.join(sat_area_dir, '*.nc')):
    try:
        date_str = os.path.basename(file)[0:7].replace('-', '')
        sat_files[date_str] = file
    except Exception as e:
        print(f"Error processing sat file {file}: {e}")

# For gw files: filenames like "wtd_merged_199001.nc" -> extract "199001" (characters 11 to 17)
for file in glob.glob(os.path.join(gw_depth_dir, '*.nc')):
    try:
        date_str = os.path.basename(file)[11:17]
        gw_files[date_str] = file
    except Exception as e:
        print(f"Error processing gw file {file}: {e}")

# Get intersection of dates and sort
dates = sorted(set(sat_files.keys()) & set(gw_files.keys()))
print(f"Found {len(dates)} unique date entries: {dates}")

# Filter dates for testing if a specific month is provided
if test_month != 'ALL':
    dates = [test_month]
    print(f"Test mode: Processing only date {test_month}")

def process_date(date):
    try:
        year = date[:4]
        month = date[4:]
        print(f"Processing date: {date} (Year: {year}, Month: {month})")
        
        if process_year != 'ALL' and year != process_year:
            print(f"Skipping {date}: Year filter.")
            return
        
        sat_file = sat_files.get(date)
        gw_file = gw_files.get(date)
        if not sat_file or not gw_file:
            print(f"Skipping {date}: Missing file(s). sat_file: {sat_file}, gw_file: {gw_file}")
            return
        
        output_file = os.path.join(output_dir, f'wetGDE_{date}.nc')
        if os.path.exists(output_file):
            print(f"Skipping {date}: Output file already exists.")
            return
        
        print(f"Processing {date}: {sat_file} + {gw_file} -> {output_file}")
        
        # Open datasets and remove any singleton dimensions
        sat_ds = xr.open_dataset(sat_file)
        gw_ds = xr.open_dataset(gw_file)
        sat_area_frac = sat_ds['satAreaFrac'].squeeze()
        wtd_merged = gw_ds['wtd_merged'].squeeze()
        
        # Optionally align arrays if needed
        sat_area_frac, wtd_merged = xr.align(sat_area_frac, wtd_merged, join='exact')
        
        print(f"{date} satAreaFrac shape: {sat_area_frac.shape}, min={float(sat_area_frac.min())}, max={float(sat_area_frac.max())}")
        print(f"{date} wtd_merged shape: {wtd_merged.shape}, min={float(wtd_merged.min())}, max={float(wtd_merged.max())}")
        
        # Convert to numpy arrays to force elementwise comparison
        sat_vals = sat_area_frac.values  # shape (16707, 43200)
        wtd_vals = wtd_merged.values       # shape (16707, 43200)
        
        # Compute boolean array for threshold: 1 if conditions met, 0 otherwise
        wetGDE_vals = np.where((sat_vals >= 50) & (wtd_vals >= -5) & (wtd_vals <= 5), 1, 0)
        print(f"{date} wetGDE computed. Unique values: {np.unique(wetGDE_vals)}")
        
        # Create a DataArray for wetGDE with the same coordinates and dims as sat_area_frac
        wetGDE_da = xr.DataArray(wetGDE_vals, coords=sat_area_frac.coords, dims=sat_area_frac.dims)
        
        # To create a new dataset that contains only the grid cells meeting the threshold,
        # we can stack, drop points where wetGDE != 1, and then unstack.
        da_stacked = wetGDE_da.stack(points=('lat', 'lon'))
        da_filtered = da_stacked.where(da_stacked == 1, drop=True).unstack('points')
        
        # Create new dataset with filtered wetGDE and corresponding coordinates.
        # Note: This dataset will only contain the grid cells that meet the threshold.
        ds_filtered = xr.Dataset({'wetGDE': da_filtered})
        
        # Add metadata to wetGDE
        ds_filtered['wetGDE'].attrs['long_name'] = "Wetland Groundwater Dependent Ecosystem (GDE)"
        ds_filtered['wetGDE'].attrs['description'] = "Boolean: True = Wetland GDE (threshold met), False = Not GDE"
        ds_filtered['wetGDE'].attrs['units'] = "boolean"
        ds_filtered['wetGDE'].attrs['threshold'] = "satAreaFrac >= 50% and -5 <= wtd_merged <= 5"
        
        # Save the new filtered dataset
        ds_filtered.to_netcdf(output_file)
        print(f"✅ Successfully created: {output_file}")
        
    except Exception as e:
        print(f"Error processing {date}: {e}")
        traceback.print_exc()
    finally:
        try:
            sat_ds.close()
        except:
            pass
        try:
            gw_ds.close()
        except:
            pass

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor() as executor:
        executor.map(process_date, dates)
    
    print(f"Processing complete! Output files are in {output_dir}")
