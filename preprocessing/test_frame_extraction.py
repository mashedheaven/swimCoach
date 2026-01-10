"""Test frame extraction integration"""

from preprocessing.frame_extractor import FrameExtractor
from pathlib import Path
from config import FEEDBACK_FRAMES_DIR

def test_extraction():
    extractor = FrameExtractor()
    
    # Test with your sample video
    video_path = "../data/raw/sample_freestyle.mp4"
    output_dir = FEEDBACK_FRAMES_DIR / "test_extraction"
    
    print(f"Testing frame extraction...")
    print(f"Video: {video_path}")
    print(f"Output: {output_dir}")
    
    try:
        frame_paths = extractor.extract_frames(
            video_path=video_path,
            output_dir=output_dir,
            frame_rate=5,
            show_progress=True
        )
        
        print(f"\n✅ Success! Extracted {len(frame_paths)} frames")
        print(f"Sample frames:")
        for i, path in enumerate(frame_paths[:5]):
            print(f"  {i+1}. {path}")
            
    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    test_extraction()
