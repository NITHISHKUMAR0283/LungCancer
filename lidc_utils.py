"""
LIDC-IDRI Dataset Utilities
Handles downloading, parsing, and processing LIDC-IDRI data.
"""

import os
import pydicom
import numpy as np
from pathlib import Path
from typing import List, Tuple, Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LIDCDataset:
    """Interface for LIDC-IDRI dataset management."""
    
    def __init__(self, data_dir: str = "./sample_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
    
    def get_available_patients(self) -> List[str]:
        """List available LIDC patient folders."""
        patients = []
        if self.data_dir.exists():
            for item in self.data_dir.iterdir():
                if item.is_dir() and item.name.startswith("LIDC-IDRI"):
                    patients.append(item.name)
        return sorted(patients)
    
    def get_patient_path(self, patient_id: str) -> Optional[Path]:
        """Get path to patient data."""
        patient_path = self.data_dir / patient_id
        if patient_path.exists():
            return patient_path
        return None
    
    def find_dicom_series(self, patient_path: Path) -> List[Path]:
        """Find all DICOM series in a patient folder."""
        series_paths = []
        
        # Recursive search for .dcm files
        for dcm_file in patient_path.rglob("*.dcm"):
            series_dir = dcm_file.parent
            if series_dir not in series_paths:
                series_paths.append(series_dir)
        
        return sorted(series_paths)
    
    def load_dicom_series(self, series_path: Path) -> Tuple[np.ndarray, List, Dict]:
        """
        Load a DICOM series and reconstruct 3D volume.
        
        Args:
            series_path: Path to folder containing DICOM files
            
        Returns:
            (volume_3d, slices, metadata_dict)
        """        # Convert string path to Path object if needed
        series_path = Path(series_path)
                # Read all DICOM files in directory
        dicom_files = list(series_path.glob("*.dcm"))
        
        if not dicom_files:
            logger.warning(f"No DICOM files found in {series_path}")
            return None, [], {}
        
        logger.info(f"Loading {len(dicom_files)} DICOM files from {series_path.name}")
        
        try:
            # Read all slices
            slices = []
            for dcm_file in dicom_files:
                try:
                    dcm = pydicom.dcmread(str(dcm_file))
                    slices.append(dcm)
                except Exception as e:
                    logger.warning(f"Failed to read {dcm_file.name}: {e}")
                    continue
            
            if not slices:
                return None, [], {}
            
            # Sort by z-position (ImagePositionPatient[2])
            try:
                slices = sorted(
                    slices,
                    key=lambda s: float(s.ImagePositionPatient[2]) if hasattr(s, 'ImagePositionPatient') else 0
                )
            except:
                logger.warning("Could not sort slices by position")
            
            # Extract metadata
            metadata = self._extract_metadata(slices[0])
            
            # Convert to Hounsfield Units and create 3D volume
            volume = self._get_pixels_hu(slices)
            
            logger.info(f"Successfully loaded volume with shape {volume.shape}")
            
            return volume, slices, metadata
        
        except Exception as e:
            logger.error(f"Error loading DICOM series: {e}")
            return None, [], {}
    
    def _get_pixels_hu(self, slices: List) -> np.ndarray:
        """
        Convert DICOM pixel data to Hounsfield Units (HU).
        
        Args:
            slices: List of pydicom Dataset objects
            
        Returns:
            3D numpy array in Hounsfield Units
        """
        # Stack pixel arrays
        image = np.stack([s.pixel_array for s in slices])
        image = image.astype(np.int16)
        
        # Convert to Hounsfield Units using slope and intercept
        for i, s in enumerate(slices):
            try:
                slope = float(s.RescaleSlope) if hasattr(s, 'RescaleSlope') else 1.0
                intercept = float(s.RescaleIntercept) if hasattr(s, 'RescaleIntercept') else 0.0
                
                if slope != 1:
                    image[i] = slope * image[i].astype(np.float64)
                
                image[i] += np.int16(intercept)
            except:
                pass
        
        # Clip to typical lung window
        image = np.clip(image, -1000, 400)
        
        return image.astype(np.float32)
    
    def _extract_metadata(self, dcm: pydicom.Dataset) -> Dict:
        """Extract useful metadata from DICOM file."""
        metadata = {}
        
        # Patient info
        if hasattr(dcm, 'PatientID'):
            metadata['patient_id'] = str(dcm.PatientID)
        
        if hasattr(dcm, 'PatientName'):
            metadata['patient_name'] = str(dcm.PatientName)
        
        if hasattr(dcm, 'PatientAge'):
            metadata['patient_age'] = str(dcm.PatientAge)
        
        if hasattr(dcm, 'PatientSex'):
            metadata['patient_sex'] = str(dcm.PatientSex)
        
        # Study info
        if hasattr(dcm, 'StudyDate'):
            metadata['study_date'] = str(dcm.StudyDate)
        
        if hasattr(dcm, 'StudyTime'):
            metadata['study_time'] = str(dcm.StudyTime)
        
        # Image info
        if hasattr(dcm, 'PixelSpacing'):
            try:
                spacing = dcm.PixelSpacing
                metadata['pixel_spacing'] = (float(spacing[0]), float(spacing[1]))
            except:
                pass
        
        if hasattr(dcm, 'SliceThickness'):
            try:
                metadata['slice_thickness'] = float(dcm.SliceThickness)
            except:
                pass
        
        if hasattr(dcm, 'Modality'):
            metadata['modality'] = str(dcm.Modality)
        
        return metadata
    
    def resample_volume(self, volume: np.ndarray, 
                       original_spacing: Tuple[float, float, float] = (1.0, 1.0, 1.0),
                       target_spacing: Tuple[float, float, float] = (1.0, 1.0, 1.0)) -> np.ndarray:
        """
        Resample volume to isotropic voxel size.
        
        Args:
            volume: 3D array
            original_spacing: (height_mm, width_mm, depth_mm)
            target_spacing: Target voxel spacing
            
        Returns:
            Resampled volume
        """
        from scipy import ndimage
        
        scale_factors = np.array(original_spacing) / np.array(target_spacing)
        resampled = ndimage.zoom(volume, scale_factors, order=1)
        
        return resampled


def get_lidc_dataset() -> LIDCDataset:
    """Get or create LIDC dataset interface."""
    return LIDCDataset("./sample_data")


def create_sample_patient_structure():
    """Create sample directory structure for demo."""
    sample_dir = Path("./sample_data")
    sample_dir.mkdir(exist_ok=True)
    
    # Create placeholder directory for LIDC data
    demo_patient = sample_dir / "LIDC-IDRI-0001"
    demo_patient.mkdir(exist_ok=True)
    
    logger.info(f"Created sample data directory at {demo_patient}")
    
    return sample_dir


if __name__ == "__main__":
    # Test the interface
    dataset = get_lidc_dataset()
    patients = dataset.get_available_patients()
    print(f"Available patients: {patients}")
    
    if patients:
        patient_path = dataset.get_patient_path(patients[0])
        series = dataset.find_dicom_series(patient_path)
        print(f"Found {len(series)} series")
        
        if series:
            volume, slices, metadata = dataset.load_dicom_series(series[0])
            if volume is not None:
                print(f"Volume shape: {volume.shape}")
                print(f"Metadata: {metadata}")
