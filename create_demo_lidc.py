"""
Create demo LIDC-like DICOM files for immediate testing
This generates synthetic DICOM files that match LIDC structure
"""

import os
import numpy as np
from datetime import datetime
import pydicom
from pydicom.dataset import Dataset, FileDataset

def create_demo_lidc_case(patient_name="LIDC-IDRI-0001", num_slices=64):
    """Create synthetic DICOM files in LIDC directory structure."""
    
    # Create directory structure
    base_dir = f"./sample_data/{patient_name}"
    series_dir = f"{base_dir}/1.2.3.4.5.6.7.8.9"  # Fake SeriesInstanceUID
    os.makedirs(series_dir, exist_ok=True)
    
    print(f"📁 Creating LIDC demo case: {patient_name}")
    print(f"   Series path: {series_dir}")
    
    # Create synthetic CT volume with realistic tissue
    height, width = 512, 512
    
    # Start with soft tissue background (water/muscle ~20 HU)
    ct_volume = np.full((num_slices, height, width), 20, dtype=np.int16)
    
    # Add body boundary (skin/muscle ~60 HU)
    for z in range(num_slices):
        y, x = np.ogrid[:height, :width]
        body_mask = ((x - width//2)**2 + (y - height//2)**2) < 30000
        ct_volume[z][body_mask] = np.random.randint(40, 80)
    
    # Add ribs/bones (~400 HU)
    for z in range(num_slices):
        y, x = np.ogrid[:height, :width]
        # Left ribs
        rib_l = ((x - 100)**2 + (y - height//2)**2) < 500
        ct_volume[z][rib_l] = np.random.randint(350, 450)
        # Right ribs
        rib_r = ((x - width + 100)**2 + (y - height//2)**2) < 500
        ct_volume[z][rib_r] = np.random.randint(350, 450)
    
    # Add lungs (air-filled, ~-500 to -300 HU)
    for z in range(num_slices):
        y, x = np.ogrid[:height, :width]
        # Left lung
        lung_mask_l = ((x - 150)**2 + (y - height//2)**2) < 12000
        lung_l = lung_mask_l & (((x - width//2)**2 + (y - height//2)**2) < 30000)
        ct_volume[z][lung_l] = np.random.randint(-500, -350)
        
        # Right lung
        lung_mask_r = ((x - width + 150)**2 + (y - height//2)**2) < 12000
        lung_r = lung_mask_r & (((x - width//2)**2 + (y - height//2)**2) < 30000)
        ct_volume[z][lung_r] = np.random.randint(-500, -350)
    
    # Add heart/mediastinum (~40-60 HU)
    for z in range(num_slices):
        y, x = np.ogrid[:height, :width]
        heart_mask = ((x - width//2)**2 + (y - height//2)**2) < 2000
        ct_volume[z][heart_mask] = np.random.randint(40, 80)
    
    # Add synthetic nodules (solid tissue, 100-200 HU)
    nodule_centers = [
        (32, 200, 150, 20),   # z, y, x, radius
        (40, 320, 280, 15),
        (50, 180, 350, 18),
    ]
    
    for z, y, x, r in nodule_centers:
        if 0 <= z < num_slices:
            yy, xx = np.ogrid[:height, :width]
            dist = np.sqrt((xx - x)**2 + (yy - y)**2)
            mask = dist <= r
            ct_volume[z][mask] = np.random.randint(100, 200)
    
    # Create DICOM files for each slice
    file_meta = Dataset()
    file_meta.MediaStorageSOPClassUID = '1.2.840.10008.5.1.4.1.1.2'  # CT Image Storage
    file_meta.MediaStorageSOPInstanceUID = '1.2.3'
    file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
    
    for i in range(num_slices):
        # Create FileDataset instance
        filename = os.path.join(series_dir, f"{i:04d}.dcm")
        
        ds = FileDataset(
            filename,
            {},
            file_meta=file_meta,
            preamble=b"\0" * 128,
        )
        
        # Set required DICOM attributes
        ds.is_little_endian = True
        ds.is_implicit_VR = True
        
        # Patient info
        ds.PatientName = patient_name
        ds.PatientID = patient_name
        ds.PatientAge = "065Y"
        ds.PatientSex = "M"
        
        # Study/Series info
        ds.StudyInstanceUID = "1.2.3.4.5.6"
        ds.SeriesInstanceUID = "1.2.3.4.5.6.7.8.9"
        ds.SOPInstanceUID = f"1.2.3.4.5.6.7.8.9.{i}"
        ds.SOPClassUID = '1.2.840.10008.5.1.4.1.1.2'
        
        # Image info
        ds.StudyDate = datetime.now().strftime('%Y%m%d')
        ds.StudyTime = datetime.now().strftime('%H%M%S')
        ds.SeriesDate = datetime.now().strftime('%Y%m%d')
        ds.SeriesTime = datetime.now().strftime('%H%M%S')
        
        # Image positioning
        ds.ImagePositionPatient = [0, 0, float(i * 1.0)]  # 1mm slice thickness
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        
        # Pixel info
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.Rows = height
        ds.Columns = width
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1
        
        # Pixel spacing and slice thickness
        ds.PixelSpacing = [1.0, 1.0]  # 1mm x 1mm
        ds.SliceThickness = 1.0  # 1mm
        
        # Rescale for HU conversion
        ds.RescaleIntercept = 0
        ds.RescaleSlope = 1
        
        # Pixel data
        slice_data = ct_volume[i].astype(np.int16)
        ds.PixelData = slice_data.tobytes()
        
        # Save DICOM file
        ds.save_as(filename, write_like_original=False)
    
    print(f"✅ Created {num_slices} DICOM slices")
    return series_dir


if __name__ == "__main__":
    print("🏥 Creating demo LIDC-IDRI test cases...\n")
    
    # Create 3 demo cases
    cases = [
        ("LIDC-IDRI-0001", 64),
        ("LIDC-IDRI-0002", 80),
        ("LIDC-IDRI-0003", 72),
    ]
    
    for patient_name, num_slices in cases:
        create_demo_lidc_case(patient_name, num_slices)
        print()
    
    print("✅ Demo LIDC cases created successfully!")
    print("   You can now use Real Data Mode in the web app")
    print("   📊 http://localhost:8502 → Select '🏥 Real Data (LIDC)'")
