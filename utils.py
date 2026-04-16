"""
Utility functions for DeepLung 3D system.
Includes helper functions for visualization, I/O, and data manipulation.
"""

import numpy as np
import cv2
import matplotlib.pyplot as plt
import streamlit as st
from io import BytesIO


def normalize_volume(volume):
    """
    Normalize 3D volume to [0, 1] range for display.
    
    Args:
        volume: 3D numpy array
        
    Returns:
        Normalized volume in range [0, 1]
    """
    v_min, v_max = volume.min(), volume.max()
    if v_max == v_min:
        return np.zeros_like(volume, dtype=np.float32)
    return (volume - v_min) / (v_max - v_min)


def get_slice(volume, slice_idx, axis=2):
    """
    Extract a slice from 3D volume.
    
    Args:
        volume: 3D numpy array
        slice_idx: Index of slice to extract
        axis: Axis along which to slice (0, 1, or 2)
        
    Returns:
        2D numpy array representing the slice
    """
    if axis == 0:
        return volume[slice_idx, :, :]
    elif axis == 1:
        return volume[:, slice_idx, :]
    elif axis == 2:
        return volume[:, :, slice_idx]
    else:
        raise ValueError("axis must be 0, 1, or 2")


def overlay_heatmap_on_slice(slice_img, heatmap, alpha=0.6, colormap='jet'):
    """
    Overlay a heatmap on a CT scan slice.
    
    Args:
        slice_img: 2D grayscale image (normalized to [0, 1])
        heatmap: 2D heatmap (normalized to [0, 1])
        alpha: Transparency level for heatmap (0-1)
        colormap: Matplotlib colormap name
        
    Returns:
        3D RGB image with heatmap overlay
    """
    # Convert grayscale to RGB (3 channels)
    img_rgb = np.stack([slice_img] * 3, axis=-1)
    
    # Apply colormap to heatmap
    cmap = plt.get_cmap(colormap)
    heatmap_rgb = cmap(heatmap)[:, :, :3]  # Get RGB only
    
    # Blend
    result = (1 - alpha) * img_rgb + alpha * heatmap_rgb
    return np.clip(result, 0, 1)


def draw_bounding_boxes(image, bboxes):
    """
    Draw bounding boxes on a 2D image.
    
    Args:
        image: 2D or 3D numpy array (will be converted to 8-bit)
        bboxes: List of bounding boxes [(x1, y1, x2, y2), ...]
        
    Returns:
        Image with drawn bounding boxes
    """
    # Convert to 8-bit BGR for OpenCV
    if len(image.shape) == 2:
        img_bgr = cv2.cvtColor((image * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    else:
        img_bgr = (image * 255).astype(np.uint8)
    
    # Draw boxes
    for (x1, y1, x2, y2) in bboxes:
        cv2.rectangle(img_bgr, (int(x1), int(y1)), (int(x2), int(y2)), 
                      (0, 255, 0), 3)  # Green boxes
    
    # Convert back to normalized float
    return img_bgr.astype(np.float32) / 255


def get_risk_color(risk_score):
    """
    Map risk score to HTML color for UI.
    
    Args:
        risk_score: Float between 0 and 100
        
    Returns:
        RGB tuple or color name string
    """
    if risk_score < 30:
        return "#2ecc71"  # Green
    elif risk_score < 70:
        return "#f39c12"  # Orange
    else:
        return "#e74c3c"  # Red


def get_risk_level_text(risk_score):
    """
    Convert risk score to clinical decision text.
    """
    if risk_score < 30:
        return "LOW"
    elif risk_score < 70:
        return "MEDIUM"
    else:
        return "HIGH"


def get_clinical_recommendation(risk_score):
    """
    Get clinical recommendation based on risk score.
    """
    if risk_score < 30:
        return "Annual Screening"
    elif risk_score < 70:
        return "Follow-up CT in 3-6 months"
    else:
        return "Immediate Biopsy Recommended"


def create_figure_with_subplot(img_data, title="Slice", cmap='gray', figsize=(8, 8)):
    """
    Create a matplotlib figure for Streamlit display.
    
    Args:
        img_data: 2D numpy array
        title: Title for the figure
        cmap: Colormap to use
        figsize: Figure size tuple
        
    Returns:
        PIL Image object
    """
    fig, ax = plt.subplots(figsize=figsize)
    ax.imshow(img_data, cmap=cmap)
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.axis('off')
    
    # Convert to PIL Image
    buf = BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', dpi=100)
    buf.seek(0)
    plt.close(fig)
    
    return buf


def simulate_3d_ctscan(height=256, width=256, depth=64):
    """
    Create a realistic synthetic 3D CT scan for demo purposes.
    
    Args:
        height, width, depth: Dimensions of the volume
        
    Returns:
        3D numpy array representing CT scan
    """
    volume = np.zeros((height, width, depth))
    
    # Add realistic background (lung air: low HU)
    volume += np.random.normal(-400, 50, (height, width, depth))
    
    # Add simulated lung tissue regions
    center_h, center_w = height // 2, width // 2
    
    # Create coordinate grids for proper broadcasting
    coords_h = np.arange(height)[:, np.newaxis, np.newaxis]
    coords_w = np.arange(width)[np.newaxis, :, np.newaxis]
    coords_d = np.arange(depth)[np.newaxis, np.newaxis, :]
    
    # Left lung - create mask for all slices
    left_lung_mask = ((coords_w - center_w + 80) ** 2 + (coords_h - center_h) ** 2) < 8000
    volume[left_lung_mask] = np.random.normal(-300, 60, np.sum(left_lung_mask))
    
    # Right lung - create mask for all slices
    right_lung_mask = ((coords_w - center_w - 80) ** 2 + (coords_h - center_h) ** 2) < 8000
    volume[right_lung_mask] = np.random.normal(-300, 60, np.sum(right_lung_mask))
    
    # Add simulated nodule(s)
    nodule_center = (center_h, center_w - 50, depth // 2)
    nodule_radius = 8
    nodule_mask = ((coords_h - nodule_center[0]) ** 2 + 
                   (coords_w - nodule_center[1]) ** 2 + 
                   (coords_d - nodule_center[2]) ** 2) < nodule_radius ** 2
    volume[nodule_mask] = np.random.normal(20, 30, np.sum(nodule_mask))
    
    # Clip to realistic HU range
    volume = np.clip(volume, -1000, 400)
    
    return volume


def normalize_hounsfield_units(volume, hu_min=-1000, hu_max=400):
    """
    Normalize CT volume based on Hounsfield Units (HU).
    
    Args:
        volume: 3D CT scan volume
        hu_min: Minimum HU value to clip at
        hu_max: Maximum HU value to clip at
        
    Returns:
        Normalized volume in range [0, 1]
    """
    volume = np.clip(volume, hu_min, hu_max)
    volume = (volume - hu_min) / (hu_max - hu_min)
    return volume


def generate_lung_mask(volume, threshold=0.3):
    """
    Generate a simple lung mask using threshold.
    
    Args:
        volume: 3D CT scan (normalized to [0, 1])
        threshold: Intensity threshold for lung tissue
        
    Returns:
        Binary 3D mask
    """
    return (volume > threshold).astype(np.uint8)


@st.cache_data
def get_cached_sample_scan():
    """Load or generate sample scan (cached for performance)."""
    return simulate_3d_ctscan()
