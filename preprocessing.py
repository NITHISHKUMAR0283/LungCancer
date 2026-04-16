"""
Preprocessing module for DeepLung 3D.
Handles DICOM file loading, 3D reconstruction, normalization, and lung segmentation.
"""

import numpy as np
from scipy import ndimage
import cv2
from utils import normalize_hounsfield_units, generate_lung_mask

try:
    import pydicom
    PYDICOM_AVAILABLE = True
except ImportError:
    PYDICOM_AVAILABLE = False


def load_dicom_file(file_path):
    """
    Load a single DICOM file.
    
    Args:
        file_path: Path to .dcm file
        
    Returns:
        DICOM dataset object, or None if failed
    """
    if not PYDICOM_AVAILABLE:
        return None
    
    try:
        dicom_data = pydicom.dcmread(file_path)
        return dicom_data
    except Exception as e:
        print(f"Error loading DICOM: {e}")
        return None


def dicom_to_volume(dicom_file):
    """
    Convert DICOM file to pixel array (HU values).
    
    Args:
        dicom_file: DICOM dataset object
        
    Returns:
        2D numpy array of pixel values in HU
    """
    if dicom_file is None:
        return None
    
    # Get pixel array
    pixel_array = dicom_file.pixel_array
    
    # Convert to HU if intercept/slope available (Hounsfield Units)
    if hasattr(dicom_file, 'RescaleIntercept') and hasattr(dicom_file, 'RescaleSlope'):
        slope = float(dicom_file.RescaleSlope)
        intercept = float(dicom_file.RescaleIntercept)
        pixel_array = pixel_array * slope + intercept
    
    return pixel_array.astype(np.float32)


def load_dicom_series(file_paths):
    """
    Load multiple DICOM files and reconstruct 3D volume.
    
    Args:
        file_paths: List of paths to .dcm files
        
    Returns:
        3D numpy array (volume)
    """
    slices = []
    
    for file_path in sorted(file_paths):
        dicom = load_dicom_file(file_path)
        if dicom is not None:
            pixel_array = dicom_to_volume(dicom)
            if pixel_array is not None:
                slices.append(pixel_array)
    
    if not slices:
        return None
    
    # Stack slices into 3D volume
    volume = np.stack(slices, axis=-1)
    return volume


def resample_volume(volume, original_spacing=(1.0, 1.0, 1.0), target_spacing=(1.0, 1.0, 1.0)):
    """
    Resample 3D volume to target voxel spacing.
    
    Args:
        volume: 3D numpy array
        original_spacing: Original voxel spacing (mm)
        target_spacing: Target voxel spacing (mm)
        
    Returns:
        Resampled 3D volume
    """
    scale_factors = np.array(original_spacing) / np.array(target_spacing)
    new_shape = tuple([int(s * scale) for s, scale in zip(volume.shape, scale_factors)])
    
    # Use scipy zoom for resampling
    resampled = ndimage.zoom(volume, scale_factors, order=1)
    
    return resampled


def normalize_ct_scan(volume):
    """
    Normalize CT scan to standard format.
    
    Args:
        volume: 3D CT scan volume
        
    Returns:
        Normalized volume in [0, 1]
    """
    # Clip Hounsfield Units to standard range
    volume = normalize_hounsfield_units(volume)
    return volume


def lung_segmentation(volume, threshold=0.3, min_size=100):
    """
    Segment lung region from CT scan using thresholding and morphology.
    
    Args:
        volume: Normalized 3D CT scan [0, 1]
        threshold: Intensity threshold
        min_size: Minimum connected component size
        
    Returns:
        Binary lung mask
    """
    # Apply threshold
    binary = volume > threshold
    
    # Remove small objects
    mask = ndimage.binary_opening(binary, iterations=2)
    
    # Fill holes
    mask = ndimage.binary_closing(mask, iterations=2)
    
    # Remove small components
    labeled, num_features = ndimage.label(mask)
    sizes = ndimage.sum(mask, labeled, range(num_features + 1))
    mask = np.isin(labeled, np.where(sizes > min_size)[0])
    
    return mask.astype(np.uint8)


def apply_lung_mask(volume, mask):
    """
    Apply lung mask to volume (zero out non-lung regions).
    
    Args:
        volume: 3D CT scan
        mask: Binary lung mask
        
    Returns:
        Masked volume
    """
    return volume * mask


def preprocess_ct_scan(volume):
    """
    Complete preprocessing pipeline for CT scan.
    
    Args:
        volume: Raw CT scan volume
        
    Returns:
        Tuple of (preprocessed_volume, lung_mask)
    """
    # Step 1: Normalize HU
    normalized = normalize_ct_scan(volume)
    
    # Step 2: Segment lungs
    lung_mask = lung_segmentation(normalized)
    
    # Step 3: Apply mask
    masked_volume = apply_lung_mask(normalized, lung_mask)
    
    return masked_volume, lung_mask


def extract_region_of_interest(volume, mask, padding=10):
    """
    Extract bounding box of lung region.
    
    Args:
        volume: 3D volume
        mask: Binary mask
        padding: Padding around mask
        
    Returns:
        Cropped volume and bounding box coordinates
    """
    coords = np.where(mask > 0)
    
    if len(coords[0]) == 0:
        return volume, (0, volume.shape[0], 0, volume.shape[1], 0, volume.shape[2])
    
    x_min, x_max = max(0, np.min(coords[0]) - padding), min(volume.shape[0], np.max(coords[0]) + padding)
    y_min, y_max = max(0, np.min(coords[1]) - padding), min(volume.shape[1], np.max(coords[1]) + padding)
    z_min, z_max = max(0, np.min(coords[2]) - padding), min(volume.shape[2], np.max(coords[2]) + padding)
    
    cropped = volume[x_min:x_max, y_min:y_max, z_min:z_max]
    
    return cropped, (x_min, x_max, y_min, y_max, z_min, z_max)
