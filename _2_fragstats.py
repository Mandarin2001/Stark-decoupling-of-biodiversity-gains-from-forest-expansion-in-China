# -*- coding: utf-8 -*-
import os
import shutil
import sqlite3
import glob
import pandas as pd

def create_fbt_files(source_dir, target_dir):
    """
    Generates .fbt batch files for Fragstats.
    Each .tif file gets a corresponding .fbt file.
    """
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)

    for file_name in os.listdir(source_dir):
        if file_name.endswith(".tif"):
            filename_no_ext = os.path.splitext(file_name)[0]
            
            # Construct file paths
            # Note: Fragstats usually requires forward slashes in the config content
            # source_dir is passed as the absolute path string already
            target_txt = os.path.join(target_dir, filename_no_ext) + ".txt"
            target_fbt = os.path.join(target_dir, filename_no_ext) + ".fbt"
            
            # Write configuration string
            # Format: InputPath, x, 999 (NoData), x, x, 1, x, IDF_GeoTIFF
            f = open(target_txt, 'w')
            f.write(source_dir + "/" + filename_no_ext + '.tif, x, 999, x, x, 1, x, IDF_GeoTIFF')
            f.close()
            
            # Rename .txt to .fbt
            # Handle Windows file locking issues with a retry mechanism
            try:
                if os.path.exists(target_fbt):
                    os.remove(target_fbt)
                os.rename(target_txt, target_fbt)
            except OSError:
                # If rename fails, try removing and renaming again
                try:
                    os.remove(target_fbt)
                    os.rename(target_txt, target_fbt)
                except OSError:
                    pass

def modify_thresholds(database_path, distance):
    """
    Modifies the threshold distance in the SQLite database (.db).
    Directly updates the 'frg_table_numerics' table without safety wrappers.
    """
    conn = sqlite3.connect(database_path)
    cur = conn.cursor()
    
    # Update Record ID 5 with the new distance
    sql_text = "UPDATE frg_table_numerics SET value = " + str(distance) + " WHERE rec_id = 5;"
    cur.execute(sql_text)
    
    conn.commit()
    cur.close()
    conn.close()

def run_fragstats(model_dir, fbt_dir, output_dir):
    """
    Executes the Fragstats command line (frg_cmd).
    """
    fbt_files = glob.glob(os.path.join(fbt_dir, "*.fbt"))
    
    for fbt_file in fbt_files:
        file_name = os.path.basename(fbt_file)
        name_no_ext = os.path.splitext(file_name)[0]
        
        # Define model and output paths
        model_file = os.path.join(model_dir, name_no_ext + ".fca")
        output_base = os.path.join(output_dir, name_no_ext)
        
        # Execute command
        command = f'frg_cmd -m "{model_file}" -b "{fbt_file}" -o "{output_base}"'
        os.system(command)

def recursive_add_csv_suffix(folder_path):
    """
    Recursively adds .csv suffix to output files if they lack an extension.
    """
    for item in os.listdir(folder_path):
        item_path = os.path.join(folder_path, item)
        
        if os.path.isfile(item_path):
            if item.endswith(".csv") or item.endswith(".xlsx"):
                continue
            
            # Rename file to add .csv
            new_path = item_path + ".csv"
            os.rename(item_path, new_path)
            
        elif os.path.isdir(item_path):
            recursive_add_csv_suffix(item_path)

def main():
    # ==========================================
    # Path Setup
    # ==========================================

    projected_tifs_abs_dir = 'E:/ForestBirdsV3_2/processed/AOH_forls_projected'
    
    fb_excel = './FBExcel_V2.xlsx'
    standard_fca = './Standard.fca'

    temp_dir = './temp'
    fbt_root_dir = os.path.join(temp_dir, 'fbt')
    fca_dir = os.path.join(temp_dir, 'fca')
    landscape_dir = './landscape'
    
    for d in [fbt_root_dir, fca_dir, landscape_dir]:
        os.makedirs(d, exist_ok=True)

    # ==========================================
    # Step 1: Generate .fbt files
    # ==========================================
    # Iterate through scenario folders
    for folder in os.listdir(projected_tifs_abs_dir):
        # Current Scenario Directory (Absolute Path)
        current_tif_dir = projected_tifs_abs_dir + "/" + folder
        
        # Current FBT Output Directory
        current_fbt_dir = os.path.join(fbt_root_dir, folder)
        
        # Generate FBTs
        create_fbt_files(current_tif_dir, current_fbt_dir)

    # ==========================================
    # Step 2: Generate .fca models (SQLite ops)
    # ==========================================
    bird_data = pd.read_excel(fb_excel, sheet_name=0)

    for index, bird in bird_data.iterrows():
        distance = bird['ndd_m']
        bird_name = bird['Species File']

        fca_path = os.path.join(fca_dir, bird_name + ".fca")
        db_path = os.path.join(fca_dir, bird_name + ".db")

        shutil.copy(standard_fca, fca_path)
        
        # Rename .fca to .db for SQLite access
        if os.path.exists(db_path):
            os.remove(db_path)
        os.rename(fca_path, db_path)
        
        modify_thresholds(db_path, distance)
        
        # Rename back to .fca
        if os.path.exists(fca_path):
            os.remove(fca_path)
        os.rename(db_path, fca_path)

    # ==========================================
    # Step 3: Run Fragstats
    # ==========================================
    for folder in os.listdir(fbt_root_dir):
        current_fbt_dir = os.path.join(fbt_root_dir, folder)
        current_output_dir = os.path.join(landscape_dir, folder)
        os.makedirs(current_output_dir, exist_ok=True)
        
        # Run batch processing
        run_fragstats(fca_dir, current_fbt_dir, current_output_dir)

    # ==========================================
    # Step 4: Aggregate Results to Excel
    # ==========================================
    for folder in os.listdir(landscape_dir):
        current_dir = os.path.join(landscape_dir, folder)
        if not os.path.isdir(current_dir):
            continue
            
        recursive_add_csv_suffix(current_dir)
        
        excel_path = os.path.join(landscape_dir, folder + ".xlsx")

        class_files = glob.glob(os.path.join(current_dir, "*.class.csv"))
        land_files = glob.glob(os.path.join(current_dir, "*.land.csv"))
        
        df_class = pd.DataFrame()
        df_land = pd.DataFrame()

        for file in class_files:
            try:
                df = pd.read_csv(file)
                df_class = pd.concat([df_class, df], ignore_index=True)
            except Exception:
                pass

        for file in land_files:
            try:
                df = pd.read_csv(file)
                df_land = pd.concat([df_land, df], ignore_index=True)
            except Exception:
                pass

        try:
            with pd.ExcelWriter(excel_path) as writer:
                if not df_class.empty:
                    df_class.to_excel(writer, sheet_name="class", index=False)
                if not df_land.empty:
                    df_land.to_excel(writer, sheet_name="land", index=False)
        except Exception:
            pass

if __name__ == '__main__':
    main()