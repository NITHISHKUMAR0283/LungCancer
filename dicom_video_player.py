"""
DICOM to Video Converter & Player
Convert CT slice series to MP4 video and display in Streamlit
"""

import streamlit as st
import numpy as np
import cv2
from pathlib import Path
import pydicom
import logging
from tempfile import NamedTemporaryFile
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="DICOM Video Player", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
# 🎬 DICOM to Video Player
Convert CT scan series to smooth video playback
""")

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

def apply_window_level(volume, window, level):
    """Apply window/level to volume"""
    lower = level - window / 2.0
    upper = level + window / 2.0
    windowed = np.clip((volume - lower) / (upper - lower), 0, 1)
    return windowed

def create_video_from_slices(slices, output_path, fps=15, window=1600, level=-600, brightness=0, contrast=1.0):
    """Create MP4 video from DICOM slices using h264 codec"""
    
    # Apply window/level
    windowed = apply_window_level(slices, window, level)
    
    # Apply brightness and contrast
    display = np.clip(windowed * contrast + brightness, 0, 1)
    
    # Convert to 8-bit
    display_8bit = (display * 255).astype(np.uint8)
    
    # Get dimensions
    height, width = display_8bit[0].shape
    
    # Ensure dimensions are even (required for video encoding)
    width = (width // 2) * 2
    height = (height // 2) * 2
    
    logger.info(f"Creating video: {width}x{height} @ {fps} fps, {len(display_8bit)} frames")
    
    # Use H.264 codec which all browsers support
    fourcc = cv2.VideoWriter_fourcc(*'H264')
    out = cv2.VideoWriter(output_path, fourcc, float(fps), (width, height), isColor=True)
    
    if not out.isOpened():
        # Fallback to FFV1 or MJPEG
        logger.warning("H264 not available, trying MJPEG...")
        fourcc = cv2.VideoWriter_fourcc(*'MJPG')
        out = cv2.VideoWriter(output_path, fourcc, float(fps), (width, height), isColor=True)
    
    if not out.isOpened():
        raise RuntimeError(f"Failed to open VideoWriter for {output_path}")
    
    logger.info(f"VideoWriter opened successfully")
    
    # Write frames
    frames_written = 0
    for i, frame in enumerate(display_8bit):
        try:
            # Resize if needed
            if frame.shape[0] != height or frame.shape[1] != width:
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_LINEAR)
            
            # Convert grayscale to BGR
            frame_bgr = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            
            # Add slice text (green color)
            text = f'Slice {i+1}/{len(display_8bit)}'
            cv2.putText(frame_bgr, text, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 2)
            
            # Write frame
            success = out.write(frame_bgr)
            if success:
                frames_written += 1
            else:
                logger.warning(f"Failed to write frame {i}")
        except Exception as e:
            logger.warning(f"Error writing frame {i}: {e}")
    
    out.release()
    
    logger.info(f"Video created: {output_path}, {frames_written} frames written")
    
    # Verify file was created
    if not os.path.exists(output_path):
        raise RuntimeError(f"Video file was not created: {output_path}")
    
    file_size = os.path.getsize(output_path)
    logger.info(f"Video file size: {file_size} bytes")
    
    if file_size < 1000:
        raise RuntimeError(f"Video file too small ({file_size} bytes), encoding may have failed")
    
    return output_path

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
    
    # Video settings
    st.sidebar.header("🎬 Video Settings")
    
    fps = st.sidebar.slider("Playback Speed (fps)", min_value=5, max_value=60, value=15, step=1)
    
    # Window preset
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
    
    # Manual adjustments
    col_w, col_l = st.sidebar.columns(2)
    with col_w:
        w = st.number_input("Window Width", value=w, step=100)
    with col_l:
        l = st.number_input("Window Level", value=l, step=50)
    
    # Display adjustments
    brightness = st.sidebar.slider("Brightness", -0.5, 0.5, 0.0, 0.05)
    contrast = st.sidebar.slider("Contrast", 0.3, 3.0, 1.0, 0.1)
    
    # Use session state to cache video
    if 'video_data' not in st.session_state:
        st.session_state.video_data = None
    if 'video_metadata' not in st.session_state:
        st.session_state.video_metadata = {}
    
    # Create video button
    if st.sidebar.button("🎥 Generate & Play Video", use_container_width=True):
        with st.spinner("Loading DICOM files..."):
            volume, slices = load_dicom_series(selected_series_path)
        
        if volume is None:
            st.error("Failed to load DICOM series")
        else:
            st.sidebar.success(f"✅ Loaded {volume.shape[0]} slices")
            
            with st.spinner(f"🎬 Creating video ({volume.shape[0]} frames @ {fps} fps)..."):
                # Create videos directory if it doesn't exist
                os.makedirs("./videos", exist_ok=True)
                
                # Create persistent video file
                video_file = f"./videos/ct_video_{Path(selected_series_path).parent.name}.mp4"
                
                try:
                    st.info(f"📝 Encoding {volume.shape[0]} slices to video format...")
                    
                    create_video_from_slices(
                        volume,
                        video_file,
                        fps=fps,
                        window=w,
                        level=l,
                        brightness=brightness,
                        contrast=contrast
                    )
                    
                    st.success(f"✅ Video encoded successfully!")
                    
                    # Read and store in session state
                    st.info("📂 Reading video file...")
                    with open(video_file, 'rb') as f:
                        video_data = f.read()
                    
                    if len(video_data) < 1000:
                        st.error(f"⚠️ Video file is too small ({len(video_data)} bytes). Encoding may have failed.")
                    else:
                        st.session_state.video_data = video_data
                        st.session_state.video_path = video_file
                        
                        # Store metadata
                        st.session_state.video_metadata = {
                            'slices': volume.shape[0],
                            'width': volume.shape[2],
                            'height': volume.shape[1],
                            'fps': fps,
                            'window': w,
                            'level': l,
                            'filename': Path(selected_series_path).parent.name,
                            'file_size': len(video_data)
                        }
                        
                        st.success(f"✅ Video ready! ({len(video_data) / 1024 / 1024:.1f} MB)")
                    
                except Exception as e:
                    st.error(f"❌ Error creating video: {e}")
                    st.error(f"Details: {type(e).__name__}")
                    logger.exception(e)
    
    # Display video if available
    if st.session_state.video_data:
        metadata = st.session_state.video_metadata
        
        # Display metadata
        st.subheader("📋 Series Information")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Slices", metadata['slices'])
        with col2:
            st.metric("FPS", metadata['fps'])
        with col3:
            st.metric("Window", f"W{metadata['window']}")
        with col4:
            st.metric("Level", f"L{metadata['level']}")
        
        # Display video
        st.subheader("🎬 Video Player")
        
        try:
            if st.session_state.video_data and len(st.session_state.video_data) > 10000:
                # Use Streamlit's built-in video player which handles MP4 properly
                st.video(st.session_state.video_data, format="video/mp4")
                st.info("✅ Video ready to play! Use the player controls above.")
            else:
                st.warning("⚠️ Video data is invalid or empty. Please regenerate.")
        except Exception as e:
            st.error(f"Error displaying video: {e}")
            logger.exception(e)
            
            # Try alternative display method
            try:
                st.info("Trying alternative video display...")
                if 'video_path' in st.session_state and os.path.exists(st.session_state.video_path):
                    with open(st.session_state.video_path, 'rb') as f:
                        st.video(f.read(), format="video/mp4")
            except Exception as e2:
                st.error(f"Could not display video: {e2}")
        
        # Video stats
        st.subheader("📊 Video Information")
        
        col_info1, col_info2 = st.columns(2)
        
        with col_info1:
            st.write(f"**Resolution:** {metadata['width']} x {metadata['height']} pixels")
            st.write(f"**Total Frames:** {metadata['slices']}")
            st.write(f"**Frame Rate:** {metadata['fps']} fps")
        
        with col_info2:
            duration_sec = metadata['slices'] / metadata['fps']
            st.write(f"**Duration:** {duration_sec:.1f} seconds")
            st.write(f"**Window:** W{metadata['window']} L{metadata['level']}")
        
        # Download button
        st.download_button(
            label="📥 Download Video (MP4)",
            data=st.session_state.video_data,
            file_name=f"{metadata['filename']}_ct_scan.mp4",
            mime="video/mp4"
        )
    
    # Additional info
    st.sidebar.markdown("---")
    st.sidebar.info("""
    **How to use:**
    1. Adjust video settings (FPS, windowing, brightness/contrast)
    2. Click "Generate & Play Video"
    3. Watch the smooth CT animation
    4. Download if needed
    """)
