#!/bin/bash
#SBATCH --job-name=wetgde_analysis
#SBATCH -N 1
#SBATCH -p genoa
#SBATCH -n 64
#SBATCH --mem=200G
#SBATCH --time=48:00:00
#SBATCH --output=wetgde_analysis_%j.out
#SBATCH --error=wetgde_analysis_%j.err

. /home/otoo0001/load_all_default.sh

# Run the Python script
python wet_trans_glob.py

exit 0
