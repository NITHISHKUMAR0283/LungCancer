"""
Simple DICOM Viewer - Display raw CT slices without overlays
"""

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
import pydicom
import logging
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="DICOM Viewer", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
# 🩻 Simple DICOM Viewer
View raw CT scan slices with interactive brightness/contrast controls
""")

# Find DICOM series
def find_all_dicom_series():
    """Find all DICOM series in sample_data"""
    series_list = []
    
    for item in Path("./sample_data").rglob("*.dcm"):
        series_dir = item.parent
        dcm_files = list(series_dir.glob("*.dcm"))
        if dcm_files and series_dir not in [s[1] for s in series_list]:
            series_list.append((str(series_dir), series_dir, len(dcm_files)))
    
    return sorted(series_list, key=lambda x: x[2], reverse=True)

def load_dicom_series(series_path):
    """Load all DICOM files from directory"""
    series_path = Path(series_path)
    dicom_files = sorted(series_path.glob("*.dcm"))
    
    if not dicom_files:
        return None, None
    
    slices = []
    for dcm_file in dicom_files:
        try:
            dcm = pydicom.dcmread(str(dcm_file))
            slices.append(dcm)
        except Exception as e:
            logger.warning(f"Failed to read {dcm_file.name}: {e}")
    
    if not slices:
        return None, None
    
    # Sort by position
    try:
        slices = sorted(slices, key=lambda s: float(s.ImagePositionPatient[2]) if hasattr(s, 'ImagePositionPatient') else 0)
    except:
        pass
    
    # Convert to HU
    volume = np.stack([s.pixel_array for s in slices]).astype(np.float32)
    
    for i, s in enumerate(slices):
        try:
            slope = float(s.RescaleSlope) if hasattr(s, 'RescaleSlope') else 1.0
            intercept = float(s.RescaleIntercept) if hasattr(s, 'RescaleIntercept') else 0.0
            volume[i] = slope * volume[i] + intercept
        except:
            pass
    
    # Clip to HU range
    volume = np.clip(volume, -1000, 400)
    
    return volume, slices

# Sidebar controls
st.sidebar.header("📂 Series Selection")

series_list = find_all_dicom_series()

if not series_list:
    st.error("❌ No DICOM files found in ./sample_data")
    st.info("Download LIDC data first: `python download_lidc_data.py --num-patients 5`")
else:
    series_names = [f"{Path(s[1]).parent.name} ({s[2]} slices)" for s in series_list]
    selected_idx = st.sidebar.selectbox("Select Series", range(len(series_names)), format_func=lambda i: series_names[i])
    
    selected_series_path = series_list[selected_idx][1]
    st.sidebar.caption(f"📁 {selected_series_path}")
    
    # Load series
    st.sidebar.info("Loading DICOM files...")
    volume, slices = load_dicom_series(selected_series_path)
    
    if volume is None:
        st.error("Failed to load DICOM series")
    else:
        st.sidebar.success(f"✅ Loaded {volume.shape[0]} slices")
        
        # Display parameters
        st.sidebar.header("🎨 Display Settings")
        
        # Windowing
        window_preset = st.sidebar.radio(
            "Window Preset",
            options=['lung', 'mediastinum', 'bone'],
            format_func=lambda x: {
                'lung': 'Lung (W1600 L-600)',
                'mediastinum': 'Mediastinum (W400 L40)',
                'bone': 'Bone (W2000 L400)'
            }[x]
        )
        
        window_settings = {
            'lung': (1600, -600),
            'mediastinum': (400, 40),
            'bone': (2000, 400),
        }
        
        w, l = window_settings[window_preset]
        
        # Manual window adjustment
        col_w, col_l = st.sidebar.columns(2)
        with col_w:
            w = st.number_input("Window Width", value=w, step=100)
        with col_l:
            l = st.number_input("Window Level", value=l, step=50)
        
        # Display settings
        st.sidebar.subheader("Display")
        brightness = st.sidebar.slider("Brightness", -0.5, 0.5, 0.0, 0.05)
        contrast = st.sidebar.slider("Contrast", 0.3, 3.0, 1.0, 0.1)
        interpolation = st.sidebar.selectbox("Interpolation", options=['nearest', 'bilinear', 'bicubic'])
        
        # Slice selection with playback
        st.sidebar.subheader("▶️ Navigation & Playback")
        
        # Initialize session state for playback
        if 'is_playing' not in st.session_state:
            st.session_state.is_playing = False
        if 'current_slice' not in st.session_state:
            st.session_state.current_slice = volume.shape[0] // 2
        if 'last_speed' not in st.session_state:
            st.session_state.last_speed = 10
        
        # Playback controls
        col_play, col_speed = st.sidebar.columns([1, 2])
        
        with col_play:
            if st.button("⏯️ " + ("Pause" if st.session_state.is_playing else "Play"), use_container_width=True):
                st.session_state.is_playing = not st.session_state.is_playing
        
        with col_speed:
            playback_speed = st.slider("Speed (fps)", min_value=1, max_value=30, value=10, step=1)
            st.session_state.last_speed = playback_speed
        
        # Auto-increment slice if playing
        if st.session_state.is_playing:
            st.session_state.current_slice = (st.session_state.current_slice + 1) % volume.shape[0]
        
        # Slider for manual navigation
        slice_idx = st.sidebar.slider(
            "Slice Index",
            0,
            volume.shape[0] - 1,
            st.session_state.current_slice,
            key="slice_slider"
        )
        
        # Update if slider changed
        st.session_state.current_slice = slice_idx
        
        # Auto-rerun if playing
        if st.session_state.is_playing:
            time.sleep(1.0 / playback_speed)
            st.rerun()
        
        slice_data = volume[st.session_state.current_slice]
        
        # Apply windowing
        lower = l - w / 2.0
        upper = l + w / 2.0
        windowed = np.clip((slice_data - lower) / (upper - lower), 0, 1)
        
        # Apply brightness and contrast
        display = np.clip(windowed * contrast + brightness, 0, 1)
        
        # Display
        st.header(f"📺 Slice {st.session_state.current_slice + 1} / {volume.shape[0]}")
        
        col_info, col_image = st.columns([1, 4])
        
        with col_info:
            st.subheader("📋 Info")
            st.write(f"**HU Range:** {slice_data.min():.0f} to {slice_data.max():.0f}")
            st.write(f"**Window:** W={w}, L={l}")
            st.write(f"**Display Mean:** {display.mean():.3f}")
            st.write(f"**Display Range:** {display.min():.3f} to {display.max():.3f}")
            
            if slices:
                dcm = slices[st.session_state.current_slice]
                st.write("**DICOM Info:**")
                if hasattr(dcm, 'PatientID'):
                    st.write(f"Patient: {dcm.PatientID}")
                if hasattr(dcm, 'StudyDate'):
                    st.write(f"Date: {dcm.StudyDate}")
                if hasattr(dcm, 'PixelSpacing'):
                    st.write(f"Spacing: {dcm.PixelSpacing}")
        
        with col_image:
            # Create figure with dark background
            fig, ax = plt.subplots(figsize=(12, 12), dpi=100)
            fig.patch.set_facecolor('#1a1a1a')
            ax.set_facecolor('black')
            
            # Display image
            im = ax.imshow(display, cmap='gray', interpolation=interpolation, vmin=0, vmax=1)
            ax.set_title(
                f"CT Slice {st.session_state.current_slice + 1}/{volume.shape[0]} | HU: {slice_data.min():.0f}~{slice_data.max():.0f} | W{w}L{l}",
                fontsize=14,
                fontweight='bold',
                color='white',
                pad=15
            )
            
            # Add colorbar
            cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            cbar.set_label('Intensity', color='white')
            cbar.ax.tick_params(colors='white')
            
            ax.axis('off')
            
            st.pyplot(fig, use_container_width=True)
        
        # Histogram
        st.subheader("📊 Slice Intensity Histogram")
        
        fig, ax = plt.subplots(figsize=(12, 4))
        ax.hist(slice_data.flatten(), bins=100, color='skyblue', edgecolor='black', alpha=0.7)
        ax.axvline(l - w/2, color='red', linestyle='--', label=f'Lower ({upper:.0f})', linewidth=2)
        ax.axvline(l + w/2, color='green', linestyle='--', label=f'Upper ({lower:.0f})', linewidth=2)
        ax.axvline(l, color='orange', linestyle=':', label=f'Level ({l})', linewidth=2)
        ax.set_xlabel('Hounsfield Units (HU)', fontsize=12)
        ax.set_ylabel('Frequency', fontsize=12)
        ax.set_title(f'Slice {st.session_state.current_slice + 1} Intensity Distribution', fontsize=14, fontweight='bold')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        st.pyplot(fig, use_container_width=True)
        
        # Slice comparison (3D view)
        st.subheader("🎞️ Multi-Slice Preview")
        
        num_preview = min(8, volume.shape[0])
        preview_indices = np.linspace(0, volume.shape[0]-1, num_preview).astype(int)
        
        cols = st.columns(4)
        for i, idx in enumerate(preview_indices):
            with cols[i % 4]:
                slice_preview = volume[idx]
                windowed_preview = np.clip((slice_preview - lower) / (upper - lower), 0, 1)
                
                fig, ax = plt.subplots(figsize=(4, 4))
                ax.imshow(windowed_preview, cmap='gray', interpolation='nearest')
                ax.set_title(f"Slice {idx+1}", fontsize=10, fontweight='bold')
                ax.axis('off')
                
                st.pyplot(fig, use_container_width=True)
