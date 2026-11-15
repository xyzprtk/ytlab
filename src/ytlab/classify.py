"""Channel faceless/quality classification with transparent, local methods.

Faceless: detect faces in a sample of thumbnails with OpenCV's YuNet model.
If a vision model is configured in Ollama (`YTLAB_VISION_MODEL`), ask it to
classify the thumbnail style instead, which also handles animation.

Quality: a published heuristic over titles, descriptions, engagement,
upload consistency and production signals. It is not TubeLab's AI label and
must not be presented as one.
"""
from __future__ import annotations

import base64
import json
import os
import statistics
import subprocess
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

from .core import UA, Ytlab, iso, now, video_url

MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
CLICKBAIT = {
    "shocking",
    "insane",
    "unbelievable",
    "you won't believe",
    "exposed",
    "secret",
    "must watch",
    "gone wrong",
    "destroyed",
}


def _thumbnail_urls(video_id: str) -> list[str]:
    return [
        f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
        f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
    ]


class Classifier:
    def __init__(self, client: Ytlab, vision_model: str | None = None):
        self.client = client
        self.vision_model = vision_model or os.environ.get("YTLAB_VISION_MODEL") or ""
        self.ollama_url = os.environ.get(
            "YTLAB_OLLAMA_URL", "http://127.0.0.1:11434"
        ).rstrip("/")
        self.model_path = client.cache.root / "models" / "face_detection_yunet_2023mar.onnx"
        self.thumb_dir = client.cache.root / "thumbnails"

    # ------------------------------------------------------------- images

    def _download(self, url: str, path: Path) -> bool:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=self.client.timeout) as response:
                data = response.read()
            if len(data) < 5000:
                return False
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            return True
        except Exception:  # noqa: BLE001
            return False

    def thumbnail(self, video_id: str) -> Path | None:
        path = self.thumb_dir / f"{video_id}.jpg"
        if path.exists() and path.stat().st_size > 5000:
            return path
        for url in _thumbnail_urls(video_id):
            if self._download(url, path):
                return path
        return None

    def _ensure_model(self) -> bool:
        if self.model_path.exists() and self.model_path.stat().st_size > 50000:
            return True
        return self._download(MODEL_URL, self.model_path)

    def face_stats(self, image_path: Path) -> dict:
        try:
            import cv2
        except ImportError:
            return {"available": False, "reason": "opencv-python-headless is not installed"}
        try:
            cv2.setLogLevel(0)
        except Exception:  # noqa: BLE001 - older builds have no log control
            pass
        image = cv2.imread(str(image_path))
        if image is None:
            return {"available": False, "reason": "could not read thumbnail"}
        height, width = image.shape[:2]
        faces = []
        if self._ensure_model() and hasattr(cv2, "FaceDetectorYN_create"):
            detector = cv2.FaceDetectorYN_create(
                str(self.model_path), "", (width, height), 0.6, 0.3, 5000
            )
            _, detected = detector.detect(image)
            if detected is not None:
                faces = [list(map(float, row)) for row in detected]
        elif hasattr(cv2, "CascadeClassifier"):
            cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            boxes = cascade.detectMultiScale(gray, 1.1, 5, minSize=(40, 40))
            faces = [[float(x), float(y), float(w), float(h)] for x, y, w, h in boxes]
        else:
            return {"available": False, "reason": "no face detector in this OpenCV build"}
        areas = [face[2] * face[3] for face in faces if len(face) >= 4]
        return {
            "available": True,
            "count": len(faces),
            "maxAreaRatio": round(max(areas) / (width * height), 4) if areas else 0.0,
            "width": width,
            "height": height,
        }

    def vision_style(self, image_path: Path) -> dict | None:
        if not self.vision_model:
            return None
        try:
            payload = {
                "model": self.vision_model,
                "prompt": (
                    "Classify this YouTube thumbnail. Return only JSON with keys "
                    '"style" (one of presenter, animated, faceless, mixed), '
                    '"faceCount" (integer), "confidence" (0 to 1), "notes" (short). '
                    "A presenter is a real human face. Animated is drawn or AI "
                    "cartoon. Faceless is objects, scenes or text only."
                ),
                "images": [base64.b64encode(image_path.read_bytes()).decode()],
                "stream": False,
                "format": "json",
            }
            request = urllib.request.Request(
                f"{self.ollama_url}/api/generate",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                body = json.loads(response.read())
            parsed = json.loads(body.get("response", "{}"))
            if not isinstance(parsed, dict):
                return None
            return {
                "style": str(parsed.get("style", "unknown")).lower(),
                "faceCount": int(parsed.get("faceCount", 0) or 0),
                "confidence": float(parsed.get("confidence", 0) or 0),
                "notes": str(parsed.get("notes", ""))[:200],
            }
        except Exception:  # noqa: BLE001 - a vision model is optional
            return None

    def frame_stats(self, video_id: str, seconds: int = 12) -> dict:
        """Sample real video frames. This is what separates a presenter from
        a faceless channel that uses faces only in its thumbnails."""
        key = f"frames:{video_id}:{seconds}"
        cached = self.client.cache.get(key, 7 * 86400)
        if cached is not None:
            return cached
        try:
            import cv2
        except ImportError:
            return {"available": False, "reason": "opencv-python-headless is not installed"}
        if not self._ensure_model():
            return {"available": False, "reason": "face detection model unavailable"}
        with tempfile.TemporaryDirectory() as temp:
            command = [
                self.client.python,
                "-m",
                "yt_dlp",
                "-f",
                "worstvideo[height<=360]/worstvideo/worst",
                "--download-sections",
                f"*0:00-0:{seconds:02d}",
                "--no-playlist",
                "--no-warnings",
                "--quiet",
                "-o",
                os.path.join(temp, "v.%(ext)s"),
                video_url(video_id),
            ]
            if self.client.cookies:
                command[1:1] = ["--cookies", self.client.cookies]
            process = subprocess.run(
                command, capture_output=True, text=True, timeout=150
            )
            files = [
                path
                for path in Path(temp).iterdir()
                if path.is_file()
                and path.suffix.lower() in {".mp4", ".webm", ".mkv", ".m4a", ".flv"}
            ]
            if not files:
                return {
                    "available": False,
                    "reason": (process.stderr.strip()[-300:] or "download failed"),
                }
            capture = cv2.VideoCapture(str(files[0]))
            total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if total <= 0:
                capture.release()
                result = {"available": False, "reason": "no frames in downloaded clip"}
                return result
            indexes = [int(total * fraction) for fraction in (0.15, 0.35, 0.55, 0.75, 0.9)]
            frames = []
            for index in indexes:
                capture.set(cv2.CAP_PROP_POS_FRAMES, index)
                ok, frame = capture.read()
                if not ok or frame is None:
                    continue
                height, width = frame.shape[:2]
                detector = cv2.FaceDetectorYN_create(
                    str(self.model_path), "", (width, height), 0.6, 0.3, 5000
                )
                _, detected = detector.detect(frame)
                count = 0 if detected is None else len(detected)
                areas = []
                if detected is not None:
                    areas = [float(row[2]) * float(row[3]) for row in detected]
                frames.append(
                    {
                        "faces": count,
                        "maxAreaRatio": round(max(areas) / (width * height), 4)
                        if areas
                        else 0.0,
                    }
                )
            capture.release()
        with_face = [frame for frame in frames if frame["faces"] > 0]
        result = {
            "available": True,
            "samples": len(frames),
            "framesWithFace": len(with_face),
            "frameFaceRatio": round(len(with_face) / len(frames), 2) if frames else 0.0,
            "averageFaceArea": round(
                statistics.fmean(frame["maxAreaRatio"] for frame in with_face), 4
            )
            if with_face
            else 0.0,
        }
        if result.get("available"):
            self.client.cache.set(key, result)
        return result

    # --------------------------------------------------------- faceless

    def _faceless(self, videos: list[dict], samples: int, deep: bool = False) -> dict:
        selected = videos[:samples]
        results = []
        for video in selected:
            path = self.thumbnail(video["id"])
            if not path:
                continue
            row = {"id": video["id"], "title": video.get("title")}
            row["faces"] = self.face_stats(path)
            style = self.vision_style(path)
            if style:
                row["vision"] = style
            results.append(row)
        usable = [row for row in results if row["faces"].get("available")]
        if not usable:
            return {
                "available": False,
                "reason": results[0]["faces"].get("reason") if results else "no thumbnails",
                "samples": results,
            }
        with_face = [row for row in usable if row["faces"]["count"] > 0]
        areas = [row["faces"]["maxAreaRatio"] for row in with_face]
        ratio = len(with_face) / len(usable)
        average_area = statistics.fmean(areas) if areas else 0.0
        frame_results = []
        if deep:
            for video in selected[:3]:
                stats = self.frame_stats(video["id"])
                if stats.get("available"):
                    frame_results.append({"id": video["id"], **stats})
        frame_ratio = None
        if frame_results:
            frame_ratio = round(
                statistics.fmean(item["frameFaceRatio"] for item in frame_results), 2
            )
        vision_styles = [
            row["vision"]["style"] for row in results if row.get("vision")
        ]
        if vision_styles:
            majority = Counter(vision_styles).most_common(1)[0][0]
            if majority == "presenter":
                label = "likely on-camera"
            elif majority == "animated":
                label = "likely animated"
            elif majority == "faceless":
                label = "likely faceless"
            else:
                label = "mixed"
            method = "vision-model"
        elif frame_ratio is not None:
            if frame_ratio >= 0.45:
                label = "likely on-camera"
            elif ratio >= 0.6 and frame_ratio < 0.35:
                label = "likely faceless with face-led thumbnails"
            elif ratio <= 0.2 and frame_ratio < 0.2:
                label = "likely faceless or object-led"
            else:
                label = "mixed"
            method = "video-frames"
        elif ratio >= 0.7 and average_area >= 0.03:
            label = "likely on-camera or face-led"
            method = "thumbnail-faces"
        elif ratio >= 0.4:
            label = "mixed"
            method = "thumbnail-faces"
        elif ratio <= 0.2:
            label = "likely faceless or object-led"
            method = "thumbnail-faces"
        else:
            label = "unclear"
            method = "thumbnail-faces"
        score_basis = frame_ratio if frame_ratio is not None else ratio
        return {
            "available": True,
            "label": label,
            "facelessScore": round(1 - score_basis, 2),
            "thumbnailFaceRatio": round(ratio, 2),
            "averageFaceArea": round(average_area, 4),
            "frameFaceRatio": frame_ratio,
            "method": method,
            "visionModel": self.vision_model or None,
            "samples": results,
            "frameSamples": frame_results,
        }

    # ----------------------------------------------------------- quality

    def _quality(self, channel: str, videos: list[dict], samples: int) -> dict:
        titles = [video.get("title") or "" for video in videos[:samples]]
        details = []
        for video in videos[: min(4, len(videos))]:
            try:
                details.append(self.client.get_video(video["id"])["items"][0])
            except Exception:  # noqa: BLE001
                continue
        descriptions = [item["snippet"].get("description") or "" for item in details]
        stats = [item["statistics"] for item in details]
        chapters = [bool(item.get("chapters")) for item in details]
        heights = [stat.get("maxHeight") or 0 for stat in stats]
        captions = [
            bool(item["snippet"].get("subtitleLanguages"))
            for item in details
        ]
        like_ratios = [
            (stat.get("likeCount") or 0) / stat["viewCount"]
            for stat in stats
            if stat.get("viewCount")
        ]
        comment_ratios = [
            (stat.get("commentCount") or 0) / stat["viewCount"]
            for stat in stats
            if stat.get("viewCount")
        ]
        dates = sorted(
            [video["publishedAt"] for video in videos if video.get("publishedAt")]
        )

        title_score = 5
        if titles:
            average_length = statistics.fmean(len(title) for title in titles)
            if 25 <= average_length <= 70:
                title_score = 20
            elif 15 <= average_length <= 90:
                title_score = 12
            caps = sum(1 for title in titles if title and title.upper() == title)
            if caps / len(titles) > 0.5:
                title_score -= 5
            clickbait = sum(
                1
                for title in titles
                if any(phrase in title.lower() for phrase in CLICKBAIT)
            )
            if clickbait / len(titles) >= 0.3:
                title_score -= 5
            title_score = max(0, title_score)

        description_score = 3
        if descriptions:
            average_description = statistics.fmean(len(text) for text in descriptions)
            if average_description >= 500:
                description_score = 18
            elif average_description >= 200:
                description_score = 12
            elif average_description >= 50:
                description_score = 7
            if sum(chapters) / len(descriptions) >= 0.5:
                description_score += 2
        description_score = min(20, description_score)

        engagement_score = 0
        if like_ratios:
            like_ratio = statistics.median(like_ratios)
            if like_ratio >= 0.04:
                engagement_score = 25
            elif like_ratio >= 0.02:
                engagement_score = 20
            elif like_ratio >= 0.01:
                engagement_score = 14
            elif like_ratio > 0:
                engagement_score = 8
        if comment_ratios:
            comment_ratio = statistics.median(comment_ratios)
            if comment_ratio >= 0.003:
                engagement_score = min(25, engagement_score + 3)
            elif comment_ratio >= 0.001:
                engagement_score = min(25, engagement_score + 1)

        if len(dates) >= 3:
            from datetime import datetime

            parsed = [
                datetime.fromisoformat(value.replace("Z", "+00:00")) for value in dates
            ]
            gaps = [
                (parsed[index + 1] - parsed[index]).total_seconds() / 86400
                for index in range(len(parsed) - 1)
            ]
            median_gap = statistics.median(gaps)
            if median_gap <= 14:
                consistency_score = 15
            elif median_gap <= 30:
                consistency_score = 11
            elif median_gap <= 60:
                consistency_score = 7
            else:
                consistency_score = 3
        else:
            consistency_score = 7

        production_score = 0
        if heights:
            best_height = max(heights)
            if best_height >= 1080:
                production_score += 10
            elif best_height >= 720:
                production_score += 6
            elif best_height > 0:
                production_score += 2
        if captions and sum(captions) / len(captions) >= 0.5:
            production_score += 5
        durations = [video.get("duration") or 0 for video in videos]
        if durations and statistics.median(durations) >= 180:
            production_score += 5
        production_score = min(20, production_score)

        total = (
            title_score
            + description_score
            + engagement_score
            + consistency_score
            + production_score
        )
        label = "positive" if total >= 70 else "neutral" if total >= 40 else "negative"
        return {
            "label": label,
            "score": int(total),
            "method": "published heuristic",
            "components": {
                "titles": {"score": title_score, "max": 20, "sample": titles[:5]},
                "description": {
                    "score": description_score,
                    "max": 20,
                    "averageLength": round(
                        statistics.fmean(len(text) for text in descriptions), 1
                    )
                    if descriptions
                    else 0,
                    "chaptersShare": round(sum(chapters) / len(chapters), 2)
                    if chapters
                    else 0,
                },
                "engagement": {
                    "score": engagement_score,
                    "max": 25,
                    "medianLikeRatio": round(statistics.median(like_ratios), 4)
                    if like_ratios
                    else None,
                    "medianCommentRatio": round(statistics.median(comment_ratios), 4)
                    if comment_ratios
                    else None,
                },
                "consistency": {"score": consistency_score, "max": 15},
                "production": {
                    "score": production_score,
                    "max": 20,
                    "maxHeight": max(heights) if heights else None,
                    "captionsShare": round(sum(captions) / len(captions), 2)
                    if captions
                    else 0,
                },
            },
        }

    # -------------------------------------------------------------- run

    def classify(
        self,
        channel: str,
        samples: int = 10,
        quality_samples: int = 8,
        deep: bool = False,
    ) -> dict:
        info = self.client.get_channel(channel)
        listing = self.client.get_channel_videos(info["id"], limit=20)
        videos = listing["item"].get("videos") or []
        return {
            "channel": {
                "id": info["id"],
                "title": info["snippet"]["title"],
                "handle": info["snippet"].get("handle"),
                "subscribers": info["statistics"].get("subscribers"),
                "videoSample": len(videos),
            },
            "time": iso(now()),
            "faceless": self._faceless(videos, samples, deep=deep),
            "quality": self._quality(info["id"], videos, quality_samples),
            "caveats": [
                "Faceless detection from thumbnails is a signal, not proof. "
                "Stock faces and cartoon faces can confuse it.",
                "Quality is a transparent heuristic over public signals, not "
                "TubeLab's AI quality label.",
            ],
            "_meta": {"source": "thumbnails + public video metadata"},
        }
