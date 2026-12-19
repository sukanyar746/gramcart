"""Download the product photos linked in the team's Excel (data/image_urls.json) into data/images/.

Run once on a computer with internet:   python scripts/fetch_images.py
The server also tries this by itself in the background when it starts. Photos replace the drawn illustrations;
items whose link no longer works keep the illustration. Delete a photo from data/images to fetch it again.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.varieties import fetch_photos  # noqa: E402

print(f"{fetch_photos()} photos saved")
