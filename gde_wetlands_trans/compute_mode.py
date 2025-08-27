import os
import xarray as xr
import numpy as np
from scipy.stats import mode
import concurrent.futures
import logging

# Set up logging configuration
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s',
                    handlers=[logging.StreamHandler()])  # You can also add a file handler to log to a file

def inspect_longitude(ds):
    """
    Inspect and log the longitude values of the dataset to ensure they are properly ordered.
    """
    if 'lon' in ds.coords:
        lon_values = ds['lon'].values
        logging.info(f"Longitude values: {lon_values[:10]}...")  # Print first 10 lon values
        if not np.all(np.diff(lon_values) >= 0):  # Check if longitude is not increasing
            logging.warning("Longitude is not sorted in increasing order!")
    else:
        logging.warning("'lon' coordinate not found in dataset.")

def manually_sort_lon_lat(ds):
    """
    Manually sort the 'lon' and 'lat' coordinates if they are not monotonically ordered.
    """
    if 'lon' in ds.coords:
        ds = ds.sortby('lon', ascending=True)  # Ensure lon is sorted in increasing order
        logging.info(f"Sorted 'lon' in increasing order.")
    else:
        logging.warning("'lon' coordinate not found in dataset.")
    
    if 'lat' in ds.coords:
        ds = ds.sortby('lat', ascending=True)  # Ensure lat is sorted in increasing order
        logging.info(f"Sorted 'lat' in increasing order.")
    else:
        logging.warning("'lat' coordinate not found in dataset.")
    
    return ds

def compute_mode_over_time(data):
    """
    Compute the mode along the time axis (axis=0) for a 3D array (time, lat, lon).
    Returns an array of shape (lat, lon) containing the mode values.
    """
    # Convert boolean data (True=1, False=0) for numerical operation
    numeric_data = np.where(data, 1, 0)  # Convert True to 1 and False to 0
    
    # Compute the mode over the time dimension (axis=0)
    m, _ = mode(numeric_data, axis=0, nan_policy='omit')
    
    # Convert back the mode result to boolean (1 -> True, 0 -> False)
    mode_values = np.where(m[0] == 1, True, False)
    
    return mode_values

def compute_time_modes(input_pattern, var_name, start_date, end_date, output_file):
    """
    Compute the time mode for the given variable and time period from multiple NetCDF files
    and save the result as a new NetCDF file.
    This version ensures that the longitude and latitude variables are sorted.
    """
    logging.info(f"Opening files with pattern: {input_pattern}")
    
    try:
        # Open all the NetCDF files matching the pattern, combine them along their coordinates
        ds = xr.open_mfdataset(input_pattern, combine='by_coords', decode_times=False, chunks={'time': 1})
        
        # Inspect and sort the lon and lat coordinates
        inspect_longitude(ds)
        ds = manually_sort_lon_lat(ds)
        
        # Select the time period of interest
        ds = ds.sel(time=slice(start_date, end_date))
        logging.info(f"Selected time period: {start_date} to {end_date}")
        
        # Extract the variable data and process in chunks (time axis is split)
        data = ds[var_name]
        
        # Compute the mode for each chunk over the time dimension
        mode_values = compute_mode_over_time(data)
        
        # Create a new DataArray for the mode, using the lat/lon coordinates
        mode_da = xr.DataArray(
            mode_values,
            dims=ds[var_name].dims[1:],  # Skip 'time' dimension
            coords={dim: ds[dim] for dim in ds[var_name].dims[1:]}
        )
        
        logging.info(f"Saving mode data to {output_file}...")
        mode_da.to_netcdf(output_file)
        logging.info(f"Processing complete for period {start_date} to {end_date}.")
    
    except Exception as e:
        logging.error(f"Error during processing for period {start_date} to {end_date}: {e}")

def process_time_period(period_info):
    """
    Helper function to process a single time period.
    """
    input_pattern, var_name, start_date, end_date, output_dir, period = period_info
    output_file = os.path.join(output_dir, f"{period}_timmode.nc")
    compute_time_modes(input_pattern, var_name, start_date, end_date, output_file)

def main():
    # Configuration
    input_pattern = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/*.nc"  # Monthly NetCDF files
    var_name = "wetGDE"  # Variable to compute mode for
    output_dir = "/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03/climatology_1960-2019bol"
    os.makedirs(output_dir, exist_ok=True)

    # Define time periods (adjust as necessary)
    time_periods = {
        "1960-2019": ("1960-01-01", "2019-12-31"),
        "1980-2019": ("1980-01-01", "2019-12-31"),
        "1980-1999": ("1980-01-01", "1999-12-31"),
        "2000-2019": ("2000-01-01", "2019-12-31")
    }

    # Prepare data for parallel processing
    period_info = [
        (input_pattern, var_name, start_date, end_date, output_dir, period)
        for period, (start_date, end_date) in time_periods.items()
    ]
    
    # Use ProcessPoolExecutor for parallel processing
    with concurrent.futures.ProcessPoolExecutor() as executor:
        # Map the processing function to each time period
        executor.map(process_time_period, period_info)

    logging.info("All time mode processing complete.")
    logging.info(f"Outputs are located in: {output_dir}")

if __name__ == "__main__":
    main()
