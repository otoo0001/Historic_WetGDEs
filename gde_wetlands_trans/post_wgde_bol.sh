#!/bin/bash
#SBATCH -p genoa                   # Partition name
#SBATCH --nodes=1                  # Use 1 node
##SBATCH --ntasks=8                 # 8 tasks (CPU cores) per node
#SBATCH --time=72:00:00            # 72 hours time limit
#SBATCH --exclusive                # Exclusive use of nodes (no sharing)
#SBATCH --mail-type=BEGIN,END,FAIL  # Email on job start, end, fail
#SBATCH --mail-user=nicholetylor@gmail.com  # Notification email address
#SBATCH --job-name=bol_gde
#SBATCH -o %x_%j.out               # Standard output log
#SBATCH -e %x_%j.err               # Standard error log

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
mkdir -p "$OUTPUT_DIR"
echo "Input directory: ${INPUT_DIR}"
echo "Output directory: ${OUTPUT_DIR}"

# Define period ranges
FULL_START="1960-01-01"
FULL_END="2019-12-31"
LAST40_START="1980-01-01"
LAST40_END="2019-12-31"
PERIOD1_START="1980-01-01"
PERIOD1_END="1999-12-31"
PERIOD2_START="2000-01-01"
PERIOD2_END="2019-12-31"

echo "Defined period ranges:"
echo "  Full period: ${FULL_START} to ${FULL_END}"
echo "  Last 40 years: ${LAST40_START} to ${LAST40_END}"
echo "  Period 1: ${PERIOD1_START} to ${PERIOD1_END}"
echo "  Period 2: ${PERIOD2_START} to ${PERIOD2_END}"

# ------------------------------
# Full period (1960-2019) statistics without intermediate merge
# ------------------------------
echo "------------------------------------------"
echo "Processing full period (1960-2019) statistics..."
echo "Converting boolean to numeric (True=1, False=0) for 1960-2019..."
cdo -f nc -seldate,${FULL_START},${FULL_END} -mergetime -expr,"wetGDE_numeric=wetGDE*1" ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/1960-2019_numeric.nc

echo "Computing time mean for 1960-2019..."
cdo -f nc timmean ${OUTPUT_DIR}/1960-2019_numeric.nc ${OUTPUT_DIR}/1960-2019_timmean.nc
echo "Time mean for 1960-2019 saved to ${OUTPUT_DIR}/1960-2019_timmean.nc"

# ------------------------------
# Last 40-year period (1980-2019) statistics and monthly average
# ------------------------------
echo "------------------------------------------"
echo "Processing last 40-year period (1980-2019)..."
echo "Converting boolean to numeric (True=1, False=0) for 1980-2019..."
cdo -f nc -seldate,${LAST40_START},${LAST40_END} -mergetime -expr,"wetGDE_numeric=wetGDE*1" ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/1980-2019_numeric.nc

echo "Computing time mean for 1980-2019..."
cdo -f nc timmean ${OUTPUT_DIR}/1980-2019_numeric.nc ${OUTPUT_DIR}/1980-2019_timmean.nc
echo "Time mean for 1980-2019 saved to ${OUTPUT_DIR}/1980-2019_timmean.nc"

echo "Computing monthly average for 1980-2019..."
cdo -f nc ymonavg -seldate,${LAST40_START},${LAST40_END} -mergetime ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/1980-2019_ymonavg.nc
echo "Monthly average for 1980-2019 saved to ${OUTPUT_DIR}/1980-2019_ymonavg.nc"

# ------------------------------
# Subperiod 1 (1980-1999) statistics and monthly average
# ------------------------------
echo "------------------------------------------"
echo "Processing subperiod 1 (1980-1999)..."
echo "Converting boolean to numeric (True=1, False=0) for 1980-1999..."
cdo -f nc -seldate,${PERIOD1_START},${PERIOD1_END} -mergetime -expr,"wetGDE_numeric=wetGDE*1" ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/1980-1999_numeric.nc

echo "Computing time mean for 1980-1999..."
cdo -f nc timmean ${OUTPUT_DIR}/1980-1999_numeric.nc ${OUTPUT_DIR}/1980-1999_timmean.nc
echo "Time mean for 1980-1999 saved to ${OUTPUT_DIR}/1980-1999_timmean.nc"

echo "Computing monthly average for 1980-1999..."
cdo -f nc ymonavg -seldate,${PERIOD1_START},${PERIOD1_END} -mergetime ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/1980-1999_ymonavg.nc
echo "Monthly average for 1980-1999 saved to ${OUTPUT_DIR}/1980-1999_ymonavg.nc"

# ------------------------------
# Subperiod 2 (2000-2019) statistics and monthly average
# ------------------------------
echo "------------------------------------------"
echo "Processing subperiod 2 (2000-2019)..."
echo "Converting boolean to numeric (True=1, False=0) for 2000-2019..."
cdo -f nc -seldate,${PERIOD2_START},${PERIOD2_END} -mergetime -expr,"wetGDE_numeric=wetGDE*1" ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/2000-2019_numeric.nc

echo "Computing time mean for 2000-2019..."
cdo -f nc timmean ${OUTPUT_DIR}/2000-2019_numeric.nc ${OUTPUT_DIR}/2000-2019_timmean.nc
echo "Time mean for 2000-2019 saved to ${OUTPUT_DIR}/2000-2019_timmean.nc"

echo "Computing monthly average for 2000-2019..."
cdo -f nc ymonavg -seldate,${PERIOD2_START},${PERIOD2_END} -mergetime ${INPUT_DIR}/*.nc ${OUTPUT_DIR}/2000-2019_ymonavg.nc
echo "Monthly average for 2000-2019 saved to ${OUTPUT_DIR}/2000-2019_ymonavg.nc"

echo "=========================================="
echo "All processing complete."
echo "Outputs are located in: ${OUTPUT_DIR}"
echo "=========================================="

exit 0
