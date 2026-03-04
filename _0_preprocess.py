# -*- coding: utf-8 -*-
import os
import shutil
import pandas as pd
import arcpy
from arcpy.sa import *

def main():
    # ==========================================
    # Path Setup
    # ==========================================

    raw_dir = './raw'
    temp_dir = './temp'
    proc_dir = './processed'

    eoo_alldis_dir = os.path.join(raw_dir, 'EOO_alldis')
    scenarios_dir = os.path.join(raw_dir, 'scenarios')
    dem_path = os.path.join(raw_dir, 'DEM.tif')
    fb_excel_path = './FBExcel_V2.xlsx'

    eoo_fdb_dir = os.path.join(temp_dir, 'EOO_fdb')
    eoo_fdb_reclassed_dir = os.path.join(temp_dir, 'EOO_fdb_reclassed')
    eoo_fdb_p_dir = os.path.join(proc_dir, 'EOO_fdb_p')
    scenarios_p_dir = os.path.join(proc_dir, 'scenarios_p')
    dem_p_path = os.path.join(proc_dir, 'DEM_p.tif')

    for directory in [eoo_fdb_dir, eoo_fdb_reclassed_dir, eoo_fdb_p_dir, scenarios_p_dir]:
        os.makedirs(directory, exist_ok=True)

    arcpy.env.overwriteOutput = True
    arcpy.CheckOutExtension("Spatial")

    snap_raster_ref = os.path.join(eoo_fdb_p_dir, "ahjj.tif")
    
    # ==========================================
    # Step 1: File Renaming
    # ==========================================
    # Remove suffix from filenames in the raw directory
    for file_name in os.listdir(eoo_alldis_dir):
        if '_current_01' in file_name:
            new_name = file_name.replace('_current_01', '')
            os.rename(
                os.path.join(eoo_alldis_dir, file_name),
                os.path.join(eoo_alldis_dir, new_name)
            )

    # ==========================================
    # Step 2: Filter Species (Forest-dependent Birds)
    # ==========================================

    bird_data = pd.read_excel(fb_excel_path)
    fdb_list = bird_data['Species File'].tolist()
    
    for file_name in os.listdir(eoo_alldis_dir):
        file_base_name = os.path.splitext(file_name)[0]
        if file_base_name in fdb_list:
            shutil.copyfile(
                os.path.join(eoo_alldis_dir, file_name),
                os.path.join(eoo_fdb_dir, file_name)
            )

    # ==========================================
    # Step 3: Define Projection & Reclassify
    # ==========================================
    arcpy.env.workspace = eoo_fdb_dir
    wgs84_sr = arcpy.SpatialReference(4326) # WGS 1984

    for raster in arcpy.ListRasters():
        arcpy.management.DefineProjection(raster, wgs84_sr)

    remap = arcpy.sa.RemapValue([[1, 1], [0, "NODATA"], ["NODATA", "NODATA"]])
    
    for raster in arcpy.ListRasters():
        out_reclass = arcpy.sa.Reclassify(raster, "Value", remap)
        out_reclass.save(os.path.join(eoo_fdb_reclassed_dir, raster))

    # ==========================================
    # Step 4: Resample Species Rasters
    # ==========================================
    arcpy.env.workspace = eoo_fdb_reclassed_dir

    for raster in arcpy.ListRasters():
        out_path = os.path.join(eoo_fdb_p_dir, raster)
        
        with arcpy.EnvManager(rasterStatistics="NONE", 
                              snapRaster=snap_raster_ref, 
                              pyramid="NONE"):
            arcpy.management.Resample(
                in_raster=raster,
                out_raster=out_path,
                cell_size="0.008333333333 0.008333333333",
                resampling_type="NEAREST"
            )

    # ==========================================
    # Step 5: Process Scenario Rasters
    # ==========================================
    arcpy.env.workspace = scenarios_dir
    
    for raster in arcpy.ListRasters():
        out_path = os.path.join(scenarios_p_dir, raster)

        with arcpy.EnvManager(rasterStatistics="NONE", 
                              snapRaster=snap_raster_ref, 
                              pyramid="NONE"):
            arcpy.management.Resample(
                in_raster=raster,
                out_raster=out_path,
                cell_size="0.008333333333 0.008333333333",
                resampling_type="NEAREST"
            )
        
        arcpy.management.BuildRasterAttributeTable(out_path, "Overwrite")
        
        out_set_null = arcpy.sa.SetNull(out_path, out_path, "VALUE = 0")
        out_set_null.save(out_path)

    # ==========================================
    # Step 6: Process DEM
    # ==========================================
    # Resample DEM using Bilinear interpolation for continuous data
    with arcpy.EnvManager(rasterStatistics="NONE", 
                          snapRaster=snap_raster_ref, 
                          pyramid="NONE"):
        arcpy.management.Resample(
            in_raster=dem_path,
            out_raster=dem_p_path,
            cell_size="0.008333333333 0.008333333333",
            resampling_type="BILINEAR"
        )

if __name__ == '__main__':
    main()