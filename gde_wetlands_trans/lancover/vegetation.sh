#!/bin/bash
#SBATCH --mem=160G               
#SBATCH --time=72:00:00          
#SBATCH --job-name=veg_cov
#SBATCH -N 1                    
#SBATCH -n 124                 
#SBATCH --mail-type=ALL          
#SBATCH --mail-user=nicholetylor@gmail.com
#SBATCH -o veg_cov_%j.out 
#SBATCH -e veg_cov_%j.err 

. /home/otoo0001/load_all_default.sh

INPUT_FOLDER="/scratch-shared/otoo0001/data/vegetation_type"
OUTPUT_FOLDER="/scratch-shared/otoo0001/data/vegetation_type/for_gde"
mkdir -p ${OUTPUT_FOLDER}
cd ${INPUT_FOLDER}

# Merge files from 2000 to 2019 and compute the time mean in one command.
cdo -L -f nc timmean -mergetime *-P1Y-20[0-1][0-9]-*.nc ${OUTPUT_FOLDER}/veg_class.nc

echo "Job completed."
