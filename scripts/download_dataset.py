"""Mendeley Data public SQLi dataset downloader.
Downloads the public CSV via Mendeley Data API metadata. If API metadata shape changes,
the script prints the official dataset page so the CSV can be downloaded manually.
"""
from pathlib import Path
import requests, zipfile, io, json, sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw"
OUT.mkdir(parents=True, exist_ok=True)
DATASET_ID = "sx84kj3xfz"
VERSION = "1"
PAGE = "https://data.mendeley.com/datasets/sx84kj3xfz/1"

def main():
    s = requests.Session()
    headers = {"Accept": "application/json"}
    candidates = [
        f"https://api.data.mendeley.com/datasets/{DATASET_ID}/files?version={VERSION}",
        f"https://api.data.mendeley.com/datasets/publics/{DATASET_ID}/files?version={VERSION}",
    ]
    metadata = None
    for url in candidates:
        try:
            r = s.get(url, headers=headers, timeout=30)
            if r.ok:
                metadata = r.json()
                if isinstance(metadata, dict):
                    metadata = metadata.get("files", metadata.get("results", [metadata]))
                if metadata:
                    break
        except Exception as e:
            print(f"Metadata denemesi başarısız: {e}")
    if metadata:
        for item in metadata:
            name = item.get("filename") or item.get("name") or "dataset.csv"
            details = item.get("content_details", {})
            download_url = details.get("download_url") or item.get("download_url")
            if not download_url and item.get("id"):
                for event in ("file_downloaded", "file_viewed"):
                    try:
                        rr = s.get(
                            f"https://api.data.mendeley.com/datasets/{DATASET_ID}/files/{item['id']}/{event}?version={VERSION}",
                            allow_redirects=False, timeout=30
                        )
                        if rr.is_redirect:
                            download_url = rr.headers.get("Location")
                            break
                    except Exception:
                        pass
            if download_url:
                rr = s.get(download_url, timeout=120)
                rr.raise_for_status()
                target = OUT / name
                target.write_bytes(rr.content)
                if target.suffix.lower() == ".zip":
                    with zipfile.ZipFile(target) as z:
                        z.extractall(OUT)
                print(f"İndirildi: {target}")
                return
    # Some Mendeley versions expose a zip metadata endpoint.
    try:
        r = s.get(f"https://api.data.mendeley.com/datasets/{DATASET_ID}/zip?version={VERSION}", timeout=30)
        if r.ok:
            meta = r.json()
            url = meta.get("url")
            if url:
                rr = s.get(url, timeout=180); rr.raise_for_status()
                target = OUT / "mendeley_sqli_dataset.zip"
                target.write_bytes(rr.content)
                with zipfile.ZipFile(target) as z: z.extractall(OUT)
                print(f"İndirildi ve açıldı: {OUT}")
                return
    except Exception as e:
        print(f"ZIP API denemesi: {e}")
    print("\\nOtomatik indirme API yanıtı alınamadı.")
    print("Resmî sayfayı açıp 'Download All' düğmesine basın:")
    print(PAGE)
    print(f"İnen CSV/ZIP dosyasını şu klasöre koyun: {OUT}")
    print("Ardından: python scripts/train_model.py")
    sys.exit(2)

if __name__ == "__main__":
    main()
