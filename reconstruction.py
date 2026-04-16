"""
DICOM Reconstruction with Lung Window Settings
Proper windowing and 3D volume reconstruction for LIDC-IDRI data
"""

import os
import numpy as np
import pydicom
from pathlib import Path
from typing import Tuple, List, Dict
import logging

logger = logging.getLogger(__name__)

# Lung window presets (W = width, L = level)
LUNG_WINDOW = {
    'width': 1600,   # Full lung tissue range
    'level': -600,   # Center on air-filled lungs
}

MEDIASTINUM_WINDOW = {
    'width': 400,
    'level': 40,
}

BONE_WINDOW = {
    'width': 2000,
    'level': 400,
}


def apply_window_level(volume: np.ndarray, window: int, level: int) -> np.ndarray:
    """
    Apply window/level (DICOM windowing) to CT volume for visualization.
    
    Args:
        volume: HU values (source)
        window: Window width (in HU)
        level: Window level/center (in HU)
        
    Returns:
        Windowed volume in [0, 1] for display
    """
    lower = level - window / 2.0
    upper = level + window / 2.0
    
    # Clip to window range and normalize to [0, 1]
    clipped = np.clip(volume, lower, upper)
    normalized = (clipped - lower) / (upper - lower)
    
    return normalized.astype(np.float32)


def find_dicom_series(root_path: str) -> str:
    """
    Recursively find deepest directory containing DICOM files.
    Handles TCIA downloaded structure with SeriesInstanceUID directories.
    
    Args:
        root_path: Starting path to search
        
    Returns:
        Path to directory containing .dcm files
    """
    root = Path(root_path)
    
    # Find all directories containing .dcm files
    dicom_dirs = []
    for dcm_file in root.rglob("*.dcm"):
        dicom_dir = dcm_file.parent
        dicom_dirs.append(dicom_dir)
    
    if not dicom_dirs:
        raise FileNotFoundError(f"No DICOM files found in {root_path}")
    
    # Return the deepest (most specific) directory
    deepest = max(dicom_dirs, key=lambda p: len(p.parts))
    logger.info(f"Found DICOM series in: {deepest}")
    
    return str(deepest)


def reconstruct_3d_volume(series_path: str, window_preset: str = 'lung') -> Tuple[np.ndarray, List, Dict]:
    """
    Reconstruct 3D CT volume from DICOM series with proper windowing.
    
    Args:
        series_path: Path to directory containing DICOM files
        window_preset: 'lung', 'mediastinum', or 'bone'
        
    Returns:
        Tuple of (3D volume, sorted slices, metadata)
    """
    series_path = Path(series_path)
    
    # If it's a root path, find the actual DICOM directory
    dicom_files = list(series_path.glob("*.dcm"))
    if not dicom_files:
        series_path = Path(find_dicom_series(str(series_path)))
        dicom_files = list(series_path.glob("*.dcm"))
    
    if not dicom_files:
        raise FileNotFoundError(f"No DICOM files in {series_path}")
    
    logger.info(f"Loading {len(dicom_files)} DICOM slices...")
    
    # Read all slices
    slices = []
    for dcm_file in sorted(dicom_files):
        try:
            dcm = pydicom.dcmread(str(dcm_file))
            slices.append(dcm)
        except Exception as e:
            logger.warning(f"Failed to read {dcm_file.name}: {e}")
    
    if not slices:
        raise ValueError("No valid DICOM files loaded")
    
    logger.info(f"Successfully read {len(slices)} slices")
    
    # Sort by ImagePositionPatient (z-coordinate)
    try:
        slices = sorted(
            slices,
            key=lambda s: float(s.ImagePositionPatient[2]) if hasattr(s, 'ImagePositionPatient') else 0
        )
        logger.info(f"Sorted {len(slices)} slices by position")
    except Exception as e:
        logger.warning(f"Could not sort by position: {e}")
    
    # Extract metadata from first slice
    metadata = _extract_metadata(slices[0])
    metadata['num_slices'] = len(slices)
    
    # Convert to HU and build 3D volume
    volume_hu = _get_pixels_hu(slices)
    logger.info(f"Volume shape: {volume_hu.shape}, HU range: [{volume_hu.min():.0f}, {volume_hu.max():.0f}]")
    
    # Apply window/level
    window_settings = {
        'lung': LUNG_WINDOW,
        'mediastinum': MEDIASTINUM_WINDOW,
        'bone': BONE_WINDOW,
    }
    
    ws = window_settings.get(window_preset, LUNG_WINDOW)
    volume_windowed = apply_window_level(volume_hu, ws['width'], ws['level'])
    
    logger.info(f"Applied {window_preset} window: W={ws['width']}, L={ws['level']}")
    
    return volume_windowed, slices, metadata


def _get_pixels_hu(slices: List) -> np.ndarray:
    """Convert DICOM pixel data to Hounsfield Units."""
    image = np.stack([s.pixel_array for s in slices])
    image = image.astype(np.float64)
    
    # Apply rescale slope and intercept
    for i, s in enumerate(slices):
        try:
            slope = float(s.RescaleSlope) if hasattr(s, 'RescaleSlope') else 1.0
            intercept = float(s.RescaleIntercept) if hasattr(s, 'RescaleIntercept') else 0.0
            
            image[i] = slope * image[i] + intercept
        except:
            pass
    
    return image.astype(np.float32)


def _extract_metadata(dcm: pydicom.Dataset) -> Dict:
    """Extract metadata from DICOM file."""
    metadata = {}
    
    # Patient info
    metadata['PatientID'] = str(dcm.PatientID) if hasattr(dcm, 'PatientID') else 'N/A'
    metadata['PatientName'] = str(dcm.PatientName) if hasattr(dcm, 'PatientName') else 'N/A'
    metadata['PatientAge'] = str(dcm.PatientAge) if hasattr(dcm, 'PatientAge') else 'N/A'
    metadata['PatientSex'] = str(dcm.PatientSex) if hasattr(dcm, 'PatientSex') else 'N/A'
    
    # Study/Series info
    metadata['StudyDate'] = str(dcm.StudyDate) if hasattr(dcm, 'StudyDate') else 'N/A'
    metadata['StudyTime'] = str(dcm.StudyTime) if hasattr(dcm, 'StudyTime') else 'N/A'
    metadata['SeriesInstanceUID'] = str(dcm.SeriesInstanceUID) if hasattr(dcm, 'SeriesInstanceUID') else 'N/A'
    
    # Image geometry
    if hasattr(dcm, 'PixelSpacing'):
        try:
            ps = dcm.PixelSpacing
            metadata['PixelSpacing'] = f"{float(ps[0]):.2f} x {float(ps[1]):.2f} mm"
        except:
            metadata['PixelSpacing'] = 'N/A'
    else:
        metadata['PixelSpacing'] = 'N/A'
    
    if hasattr(dcm, 'SliceThickness'):
        try:
            metadata['SliceThickness'] = f"{float(dcm.SliceThickness):.2f} mm"
        except:
            metadata['SliceThickness'] = 'N/A'
    else:
        metadata['SliceThickness'] = 'N/A'
    
    metadata['Modality'] = str(dcm.Modality) if hasattr(dcm, 'Modality') else 'N/A'
    
    return metadata


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # Test with real LIDC-IDRI-0001 data
    try:
        series_dir = find_dicom_series("./sample_data")
        volume, slices, metadata = reconstruct_3d_volume(series_dir, 'lung')
        
        print("\n✅ Successfully reconstructed 3D volume!")
        print(f"   Shape: {volume.shape}")
        print(f"   Value range: [{volume.min():.3f}, {volume.max():.3f}]")
        print(f"\n📋 Metadata:")
        for k, v in metadata.items():
            print(f"   {k}: {v}")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
