#!/bin/bash
#SBATCH -p genoa                   # Partition name
#SBATCH --nodes=1                  # Use 1 node
#SBATCH --ntasks=8                 # 8 tasks (CPU cores) per node
#SBATCH --time=72:00:00            # 72 hours time limit
#SBATCH --exclusive                # Exclusive use of nodes (no sharing)
#SBATCH --mail-type=BEGIN,END,FAIL  # Email on job start, end, fail
#SBATCH --mail-user=nicholetylor@gmail.com  # Notification email address
#SBATCH --job-name=wetgde
#SBATCH -o %x_%j.out               # Standard output log
#SBATCH -e %x_%j.err               # Standard error log

. /home/otoo0001/load_all_default.sh

# ------------------------------
# Configuration
# ------------------------------
PROCESS_YEAR="ALL"      # Process a specific year or "ALL"
TEST_MODE=1             # Set to 1 to process only TEST_YEAR; 0 to process all years
TEST_YEAR=2000         # Year to process in test mode
TEST_MONTH="200010"     # Format: YYYYMM

SAT_AREA_DIR="/gpfs/scratch1/shared/otoo0001/data/paper_2/continent_sat_area_frac/output_monthly"
GW_DEPTH_DIR="/gpfs/scratch1/shared/otoo0001/data/barry/historical_with_pump/merged/monthly_netcdf"
OUTPUT_DIR="/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03"
TEMP_MERGED="$OUTPUT_DIR/tmp_merged"

mkdir -p "$OUTPUT_DIR"
mkdir -p "$TEMP_MERGED"

# Print years for which output files already exist
existing_years=$(find "$OUTPUT_DIR" -maxdepth 1 -type f -name "*.nc" | xargs -n1 basename | cut -c1-7 | sort | uniq)
if [ -n "$existing_years" ]; then
    echo "Output files already exist for the following years:"
    echo "$existing_years"
fi

echo "Starting file processing..."
current_year=""

for sat_file in "$SAT_AREA_DIR"/*.nc; do
    base=$(basename "$sat_file")
    # Extract date in format YYYY-MM
    sat_date=$(echo "$base" | cut -c1-7)
    
    # Test mode: process only the specified month
    if [ "$TEST_MODE" -eq 1 ] && [ "$(echo "$sat_date" | tr -d "-")" != "$TEST_MONTH" ]; then
        continue
    fi
    
    # Process a specific year if needed
    if [ "$PROCESS_YEAR" != "ALL" ]; then
        year=$(echo "$sat_date" | cut -c1-4)
        if [ "$year" != "$PROCESS_YEAR" ]; then
            continue
        fi
    fi

    year=$(echo "$sat_date" | cut -c1-4)
    # If year has changed, clean temporary merged files for the previous year
    if [ -n "$current_year" ] && [ "$year" != "$current_year" ]; then
        echo "Cleaning temporary merged files for year $current_year..."
        rm -f "$TEMP_MERGED"/merged_${current_year}*.nc
    fi
    current_year=$year

    gw_date=$(echo "$sat_date" | tr -d "-")
    gw_file="$GW_DEPTH_DIR/wtd_merged_${gw_date}.nc"
    if [ ! -f "$gw_file" ]; then
        echo "No GW file for date $sat_date; skipping."
        continue
    fi
    
    output_file="$OUTPUT_DIR/$base"
    # Check if output file already exists; if yes, skip merging and processing
    if [ -f "$output_file" ]; then
        echo "Output for $sat_date exists; skipping."
        continue
    fi
    
    merged_file="$TEMP_MERGED/merged_${gw_date}.nc"
    if [ -f "$merged_file" ]; then
        echo "Merged file for $sat_date exists; using it."
    else
        echo "Merging files for date $sat_date..."
        cdo merge "$sat_file" "$gw_file" "$merged_file"
        if [ $? -ne 0 ]; then
            echo "Error merging files for $sat_date; skipping."
            continue
        fi
    fi
    
    echo "Computing wetGDE for date $sat_date..."
    cdo -f nc -expr,"wetGDE=(satAreaFrac>=0.5)*(wtd_merged>=-5)*(wtd_merged<=5)" "$merged_file" "$output_file"
    if [ $? -ne 0 ]; then
        echo "Error computing wetGDE for $sat_date; skipping."
        rm -f "$merged_file"
        continue
    fi

    # Add time coordinate set at the end of the month
    year=$(echo "$sat_date" | cut -d'-' -f1)
    month=$(echo "$sat_date" | cut -d'-' -f2)
    # Get the last day of the month (GNU date required)
    last_day=$(date -d "${year}-${month}-01 +1 month -1 day" +%d)
    temp_file="${output_file}.tmp"
    echo "Adding time coordinate: ${year}-${month}-${last_day},00:00:00,1mon for $sat_date"
    cdo settaxis,${year}-${month}-${last_day},00:00:00,1mon "$output_file" "$temp_file"
    if [ $? -ne 0 ]; then
        echo "Error setting time coordinate for $sat_date; skipping."
        rm -f "$temp_file"
        continue
    fi
    mv "$temp_file" "$output_file"
    
    echo "✅ Successfully created: $output_file"
done

# Clean temporary files for the last processed year
if [ -n "$current_year" ]; then
    echo "Cleaning temporary merged files for year $current_year..."
    rm -f "$TEMP_MERGED"/merged_${current_year}*.nc
fi

echo "Processing complete!"
total_files=$(find "$OUTPUT_DIR" -maxdepth 1 -type f -name "*.nc" | wc -l)
echo "Total monthly files in $OUTPUT_DIR: $total_files"
exit 0
