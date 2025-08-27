#!/bin/bash

#SBATCH -p genoa                   # Partition name
#SBATCH --nodes=1                  # Use 1 node
#SBATCH --time=72:00:00            # 72 hours time limit
#SBATCH --exclusive                # Exclusive use of nodes (no sharing)
#SBATCH --mail-type=BEGIN,END,FAIL  # Email on job start, end, fail
#SBATCH --mail-user=nicholetylor@gmail.com  # Notification email address
#SBATCH --job-name=mode_bol
#SBATCH -o %x_%j.out               # Standard output log
#SBATCH -e %x_%j.err               # Standard error log

# Load required modules
. /home/otoo0001/load_all_default.sh

echo "=========================================="
echo "Starting on host: $(hostname)"
echo "Job ID: ${SLURM_JOB_ID}"
echo "=========================================="

# ------------------------------
# Configuration
# ------------------------------
INPUT_DIR="/gpfs/scratch1/shared/otoo0001/data/paper_2/wetland_GDE_v2025_03"
OUTPUT_DIR="${INPUT_DIR}/climatology_1960-2019bol"
MERGED_OUTPUT="${OUTPUT_DIR}/merged_mode.nc"
COMPRESSED_OUTPUT="${OUTPUT_DIR}/merged_mode_compressed.nc"
mkdir -p "$OUTPUT_DIR"
echo "Input directory: ${INPUT_DIR}"
echo "Output directory: ${OUTPUT_DIR}"

# Define time periods
declare -A PERIODS
PERIODS["1960-2019"]="1960-01-01 2019-12-31"
PERIODS["1980-2019"]="1980-01-01 2019-12-31"
PERIODS["1980-1999"]="1980-01-01 1999-12-31"
PERIODS["2000-2019"]="2000-01-01 2019-12-31"

MODE_FILES=()

# ------------------------------
# Compute Most Frequent Boolean Value (Mode) for Each Period
# ------------------------------
for period in "${!PERIODS[@]}"; do
    read start_date end_date <<< "${PERIODS[$period]}"
    
    echo "------------------------------------------"
    echo "Processing period: $period ($start_date to $end_date)"
    
    # Select data for the specific period
    echo "Selecting data for $period..."
    cdo -f nc -seldate,$start_date,$end_date -mergetime ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/${period}_selected.nc

    # Compute most frequently occurring boolean value (mode)
    echo "Computing most frequent boolean value (mode) for $period..."
    num_timesteps=$(cdo ntime ${OUTPUT_DIR}/${period}_selected.nc)
    cdo timsum ${OUTPUT_DIR}/${period}_selected.nc ${OUTPUT_DIR}/${period}_timsum.nc
    cdo gec,$((num_timesteps/2)) ${OUTPUT_DIR}/${period}_timsum.nc ${OUTPUT_DIR}/${period}_mode.nc

    echo "Most frequent boolean value for $period saved to ${OUTPUT_DIR}/${period}_mode.nc"

    # Store mode file for merging later
    MODE_FILES+=("${OUTPUT_DIR}/${period}_mode.nc")

    # Cleanup intermediate files
    rm ${OUTPUT_DIR}/${period}_selected.nc ${OUTPUT_DIR}/${period}_timsum.nc
done

# ------------------------------
# Merge All Mode Files into a Single NetCDF
# ------------------------------
echo "------------------------------------------"
echo "Merging all mode files into one NetCDF..."
cdo -f nc merge "${MODE_FILES[@]}" "$MERGED_OUTPUT"
echo "Merged mode file saved to: $MERGED_OUTPUT"

# ------------------------------
# Compress the Merged NetCDF File
# ------------------------------
echo "Compressing merged NetCDF file..."
cdo -f nc -z zip copy "$MERGED_OUTPUT" "$COMPRESSED_OUTPUT"
echo "Compressed merged mode file saved to: $COMPRESSED_OUTPUT"

# ------------------------------
# Cleanup Intermediate Mode Files
# ------------------------------
rm "${MODE_FILES[@]}" "$MERGED_OUTPUT"

echo "=========================================="
echo "All processing complete."
echo "Outputs are located in: ${OUTPUT_DIR}"
echo "=========================================="

exit 0
