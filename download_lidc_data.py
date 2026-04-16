"""
LIDC-IDRI Dataset Download Utility
Downloads specific LIDC-IDRI cases for use with DeepLung 3D.

Installation:
    pip install tcia-utils pydicom

Usage:
    python download_lidc_data.py [--patient-id LIDC-IDRI-0001] [--num-patients 5]
"""

import os
import sys
import argparse
import logging
from pathlib import Path

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


def download_lidc_series(series_uid: str, output_dir: str = "./sample_data") -> bool:
    """
    Download a single LIDC-IDRI series by SeriesInstanceUID.
    
    Args:
        series_uid: DICOM Series Instance UID
        output_dir: Where to save the data
        
    Returns:
        True if successful
    """
    try:
        from tcia_utils import nbia
    except ImportError:
        logger.error("tcia_utils not installed. Install with: pip install tcia-utils")
        return False
    
    try:
        logger.info(f"Downloading SeriesUID: {series_uid}")
        
        # Create output directory
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Download the series
        nbia.downloadSeries(
            series_data=[{"SeriesInstanceUID": series_uid}],
            path=output_dir,
            format="df"
        )
        
        logger.info(f"Successfully downloaded to {output_dir}")
        return True
        
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return False


def download_popular_lidc_cases(output_dir: str = "./sample_data", num_cases: int = 1) -> bool:
    """
    Download popular LIDC-IDRI cases with clear nodules.
    
    These are known to have good nodules for demo purposes.
    
    Args:
        output_dir: Where to save the data
        num_cases: How many cases to download (max 5 recommended)
        
    Returns:
        True if all successful
    """
    
    # Popular LIDC cases with clear nodules (SeriesInstanceUIDs)
    # These are samples - you can find more at cancerimagingarchive.net
    popular_cases = [
        # LIDC-IDRI-0001 series
        {
            "series_uid": "1.3.6.1.4.1.14519.5.2.1.6279.6001.179049373636438705059720603192",
            "patient": "LIDC-IDRI-0001",
            "description": "Clear nodules - good for demo"
        },
        # LIDC-IDRI-0002 series
        {
            "series_uid": "1.3.6.1.4.1.14519.5.2.1.6279.6001.118246313352765561726812281325",
            "patient": "LIDC-IDRI-0002",
            "description": "Multiple nodules"
        },
        # LIDC-IDRI-0003 series
        {
            "series_uid": "1.3.6.1.4.1.14519.5.2.1.6279.6001.298388104805973798149858150476",
            "patient": "LIDC-IDRI-0003",
            "description": "Challenging case"
        },
        # LIDC-IDRI-0004 series
        {
            "series_uid": "1.3.6.1.4.1.14519.5.2.1.6279.6001.213145331046303268000421970899",
            "patient": "LIDC-IDRI-0004",
            "description": "Good for validation"
        },
        # LIDC-IDRI-0005 series
        {
            "series_uid": "1.3.6.1.4.1.14519.5.2.1.6279.6001.265599541221661392314159656518",
            "patient": "LIDC-IDRI-0005",
            "description": "Complex anatomy"
        },
    ]
    
    success_count = 0
    
    for i, case in enumerate(popular_cases[:num_cases]):
        logger.info(f"\n[{i+1}/{num_cases}] Downloading {case['patient']}: {case['description']}")
        
        if download_lidc_series(case['series_uid'], output_dir):
            success_count += 1
        else:
            logger.warning(f"Failed to download {case['patient']}")
    
    logger.info(f"\nDownload complete: {success_count}/{num_cases} successful")
    
    return success_count > 0


def create_test_directory_structure():
    """Create empty sample_data structure for testing."""
    Path("./sample_data").mkdir(exist_ok=True)
    logger.info("Created ./sample_data directory")
    logger.info("Ready to download LIDC-IDRI data!")


def main():
    """Main download script."""
    parser = argparse.ArgumentParser(
        description="Download LIDC-IDRI data for DeepLung 3D"
    )
    parser.add_argument(
        "--seriesuid",
        type=str,
        help="Download specific series by SeriesInstanceUID"
    )
    parser.add_argument(
        "--num-patients",
        type=int,
        default=1,
        help="Number of popular cases to download (1-5)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="./sample_data",
        help="Output directory for downloaded data"
    )
    parser.add_argument(
        "--create-dirs-only",
        action="store_true",
        help="Only create directory structure (no download)"
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 70)
    logger.info("LIDC-IDRI Dataset Download Utility for DeepLung 3D")
    logger.info("=" * 70)
    
    if args.create_dirs_only:
        create_test_directory_structure()
        return
    
    if args.seriesuid:
        # Download specific series
        download_lidc_series(args.seriesuid, args.output_dir)
    else:
        # Download popular cases
        num_patients = min(args.num_patients, 5)
        download_popular_lidc_cases(args.output_dir, num_patients)
    
    logger.info("\n" + "=" * 70)
    logger.info("To use downloaded data in DeepLung 3D:")
    logger.info("1. Toggle 'Real Data Mode' in the sidebar")
    logger.info("2. Select a patient from the dropdown")
    logger.info("3. Select a series from the list")
    logger.info("4. Analyze!")
    logger.info("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\nDownload cancelled by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)
