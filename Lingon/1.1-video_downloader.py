"""
SwimSensei - Module 1: Video Downloader
---------------------------------------
Purpose  : Acquire swimming videos from YouTube or similar sources.
Tech Used: yt-dlp (robust YouTube downloader)
Academic : PRMLS Day1a (Data Identification)
           ISSM Module 1 (Sensing - data acquisition)
"""

import os
import yt_dlp


def download_youtube_video(
    url: str,
    output_path: str = "videos",
    filename_prefix: str = "",
    merge_output_format: str = "mp4",
    verbose: bool = False,
) -> str:
    """
    Download a YouTube video and store it locally in MP4 format.

    Args:
        url (str): YouTube video URL.
        output_path (str): Directory where the file will be saved.
        filename_prefix (str): Optional prefix for the output file name.
        merge_output_format (str): Final file format, default 'mp4'.
        verbose (bool): If True, prints detailed logs.

    Returns:
        str: Full path of the downloaded MP4 video file.

    Raises:
        RuntimeError: If download succeeds but file not found.
    """

    # ---- 1️⃣ Ensure output directory exists ------------------------------
    os.makedirs(output_path, exist_ok=True)

    # ---- 2️⃣ Construct yt-dlp options ------------------------------------
    ydl_opts = {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": merge_output_format,
        "outtmpl": os.path.join(
            output_path, f"{filename_prefix}%(title).40s.%(ext)s"
        ),
    }

    final_files = []

    # ---- 3️⃣ Hook to capture final file name after merging ---------------
    def _hook(d):
        if d.get("status") == "finished":
            f = d.get("info_dict", {}).get("filepath") or d.get("filename")
            if f:
                final_files.append(f)
                if verbose:
                    print(f"[INFO] Download complete: {f}")

    ydl_opts["progress_hooks"] = [_hook]

    # ---- 4️⃣ Download the video ------------------------------------------
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    # ---- 5️⃣ Fallback: verify output -------------------------------------
    if not final_files:
        final_files = [
            os.path.join(output_path, f)
            for f in os.listdir(output_path)
            if f.lower().endswith(f".{merge_output_format}")
        ]

    if final_files:
        print(f"[✓] Video downloaded successfully: {final_files[0]}")
        return final_files[0]
    else:
        raise RuntimeError(
            f"Download finished but no {merge_output_format} found in {output_path}."
        )


# ----------- Standalone Entry Point (for direct execution) ----------------
if __name__ == "__main__":
    print("🎬 SwimSensei: Video Downloader Module")

    # ---- Get inputs from user dynamically -------------------------------
    video_url = input("Enter YouTube video URL: ").strip()
    output_dir = input("Enter output folder name [default: videos]: ").strip() or "videos"
    prefix = input("Enter filename prefix (optional): ").strip()

    # ---- Run download ----------------------------------------------------
    try:
        path = download_youtube_video(
            url=video_url,
            output_path=output_dir,
            filename_prefix=prefix,
            merge_output_format="mp4",
            verbose=True,
        )
        print(f"[✓] Final file saved at: {path}")
    except Exception as e:
        print(f"[❌] Download failed: {e}")
