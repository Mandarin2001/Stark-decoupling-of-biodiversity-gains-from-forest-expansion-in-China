# -*- coding: utf-8 -*-
import os
import shutil
import pandas as pd
import arcpy
from arcpy.sa import *

def main():
    arcpy.env.overwriteOutput = True
    arcpy.CheckOutExtension("Spatial")

    # ==========================================
    # Path Setup
    # ==========================================

    fb_excel = './FBExcel_V2.xlsx'
    pnf_excel = r'E:\ForestBirdsV3_2\planted forest.xlsx'
    dem_p_path = './processed/DEM_p.tif'
    eoo_fdb_p_dir = './processed/EOO_fdb_p'
    scenarios_p_dir = './processed/scenarios_p'

    temp_dir = './temp'
    dem_extracted_dir = os.path.join(temp_dir, 'DEM_extracted')
    eoo_extractedbydem_dir = os.path.join(temp_dir, 'EOO_extractedbyDEM')
    aoh_dir = os.path.join(temp_dir, 'AOH')
    aoh_pnfb_dir = os.path.join(temp_dir, 'AOH_pnfb')
    aoh_pfb_dir = os.path.join(temp_dir, 'AOH_pfb')

    proc_dir = './processed'
    aoh_forls_p_dir = os.path.join(proc_dir, 'AOH_forls_p_dir')
    aoh_forarea_p_dir = os.path.join(proc_dir, 'AOH_forarea_p_dir')
    aoh_forls_projected_dir = os.path.join(proc_dir, 'AOH_forls_projected')

    directories = [
        dem_extracted_dir, eoo_extractedbydem_dir, aoh_dir,
        aoh_pnfb_dir, aoh_pfb_dir, aoh_forls_p_dir, 
        aoh_forarea_p_dir, aoh_forls_projected_dir
    ]
    for directory in directories:
        os.makedirs(directory, exist_ok=True)

    # ==========================================
    # Step 1: Extract DEM based on bird elevation range
    # ==========================================
    arcpy.management.CalculateStatistics(dem_p_path)

    bird_data = pd.read_excel(fb_excel)

    for index, bird in bird_data.iterrows():
        bird_name = bird['Species File']
        ele_down = float(bird['EleDown'])
        ele_top = float(bird['EleTop'])
        
        where_clause = "VALUE < {} OR VALUE > {}".format(ele_down, ele_top)
        out_setnull = arcpy.sa.SetNull(dem_p_path, dem_p_path, where_clause)
        out_setnull.save(os.path.join(dem_extracted_dir, bird_name + '.tif'))

    # ==========================================
    # Step 2: Clip EOO to elevation range
    # ==========================================
    arcpy.env.workspace = eoo_fdb_p_dir

    for raster in arcpy.ListRasters():
        mask_path = os.path.join(dem_extracted_dir, raster)

        if not os.path.isfile(mask_path):
            continue
            
        out_path = os.path.join(eoo_extractedbydem_dir, raster)
        
        out_extract = arcpy.sa.ExtractByMask(raster, mask_path)
        out_extract.save(out_path)

    # ==========================================
    # Step 3: Clip scenarios to the processed EOO (Generate AOH)
    # ==========================================
    # Get file lists
    raster_list = [f for f in os.listdir(eoo_extractedbydem_dir) if f.endswith(".tif")]
    mask_list = [f for f in os.listdir(scenarios_p_dir) if f.endswith(".tif")]

    # Iterate through scenarios (masks)
    for mask in mask_list:
        mask_basename = os.path.splitext(mask)[0]
        aoh_current_dir = os.path.join(aoh_dir, mask_basename)
        os.makedirs(aoh_current_dir, exist_ok=True)
        
        mask_path = os.path.join(scenarios_p_dir, mask)

        for raster in raster_list:
            outpath = os.path.join(aoh_current_dir, raster)
            raster_path = os.path.join(eoo_extractedbydem_dir, raster)

            out_extract = arcpy.sa.ExtractByMask(mask_path, raster_path)
            out_extract.save(outpath)

    # ==========================================
    # Step 4: Classify birds
    # ==========================================
    pnf_data = pd.read_excel(pnf_excel)
    pnfb_list = pnf_data['birdname'].tolist() # List of generalists

    # Iterate through AOH folders
    for folder in os.listdir(aoh_dir):
        aoh_folder_dir = os.path.join(aoh_dir, folder)
        output_folder_pnfb = os.path.join(aoh_pnfb_dir, folder)
        os.makedirs(output_folder_pnfb, exist_ok=True)
        output_folder_pfb = os.path.join(aoh_pfb_dir, folder)
        os.makedirs(output_folder_pfb, exist_ok=True)
        
        arcpy.env.workspace = aoh_folder_dir
        for raster in arcpy.ListRasters():
            raster_name = os.path.splitext(raster)[0]
            src_file = os.path.join(aoh_folder_dir, raster)
            
            if raster_name in pnfb_list:
                shutil.copy(src_file, os.path.join(output_folder_pnfb, raster))
            else:
                shutil.copy(src_file, os.path.join(output_folder_pfb, raster))

    # ==========================================
    # Step 5: For Landscape
    # ==========================================
    for folder in os.listdir(aoh_pfb_dir):
        aoh_folder_dir = os.path.join(aoh_pfb_dir, folder)
        arcpy.env.workspace = aoh_folder_dir
        
        output_dir = os.path.join(aoh_forls_p_dir, folder)
        os.makedirs(output_dir, exist_ok=True)

        for raster_name in arcpy.ListRasters():
            raster = arcpy.Raster(raster_name)
            output_raster = arcpy.sa.Con((raster == 11) | (raster == 1), 1)
            output_raster.save(os.path.join(output_dir, raster_name))

    for folder in os.listdir(aoh_pnfb_dir):
        aoh_folder_dir = os.path.join(aoh_pnfb_dir, folder)
        arcpy.env.workspace = aoh_folder_dir
        
        output_dir = os.path.join(aoh_forls_p_dir, folder)
        os.makedirs(output_dir, exist_ok=True)

        for raster_name in arcpy.ListRasters():
            raster = arcpy.Raster(raster_name)
            output_raster = arcpy.sa.Con((raster > 0), 1)
            output_raster.save(os.path.join(output_dir, raster_name))

    # ==========================================
    # Step 6: For Area
    # ==========================================

    for folder in os.listdir(aoh_pfb_dir):
        aoh_folder_dir = os.path.join(aoh_pfb_dir, folder)
        arcpy.env.workspace = aoh_folder_dir
        
        output_dir = os.path.join(aoh_forarea_p_dir, folder)
        os.makedirs(output_dir, exist_ok=True)

        for raster_name in arcpy.ListRasters():
            raster = arcpy.Raster(raster_name)
            output_raster = arcpy.sa.Con((raster == 11) | (raster == 1), 1)
            output_raster.save(os.path.join(output_dir, raster_name))

    for folder in os.listdir(aoh_pnfb_dir):
        aoh_folder_dir = os.path.join(aoh_pnfb_dir, folder)
        arcpy.env.workspace = aoh_folder_dir
        
        output_dir = os.path.join(aoh_forarea_p_dir, folder)
        os.makedirs(output_dir, exist_ok=True)

        for raster_name in arcpy.ListRasters():
            raster = arcpy.Raster(raster_name)
            output_raster = arcpy.sa.Con((raster > 0), 1)
            output_raster.save(os.path.join(output_dir, raster_name))

    # ==========================================
    # Step 7: Project Rasters
    # ==========================================

    for folder in os.listdir(aoh_forls_p_dir):
        arcpy.env.workspace = os.path.join(aoh_forls_p_dir, folder)
        target_dir = os.path.join(aoh_forls_projected_dir, folder)
        os.makedirs(target_dir, exist_ok=True)
        
        for raster in arcpy.ListRasters():
            with arcpy.EnvManager(rasterStatistics="NONE", pyramid="NONE"):
                arcpy.management.ProjectRaster(
                    in_raster=raster,
                    out_raster=os.path.join(target_dir, raster),
                    out_coor_system='PROJCS["Asia_North_Albers_Equal_Area_Conic_1",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Albers"],PARAMETER["False_Easting",0.0],PARAMETER["False_Northing",0.0],PARAMETER["central_meridian",113.0],PARAMETER["Standard_Parallel_1",25.0],PARAMETER["Standard_Parallel_2",47.0],PARAMETER["latitude_of_origin",30.0],UNIT["Meter",1.0]]',
                    resampling_type="NEAREST",
                    cell_size="964.686569472112 964.686569472112",
                    geographic_transform=None,
                    Registration_Point=None,
                    in_coor_system='GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]',
                    vertical="NO_VERTICAL"
                )

if __name__ == '__main__':
    main()