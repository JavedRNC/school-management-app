"""Uploads one Play bundle (.aab) to a closed testing track and rolls it out to that track's testers.

Used by .github/workflows/play-upload.yml (run by hand). Signs in to Google with the keyless GitHub sign-in
(Workload Identity Federation) that google-github-actions/auth set up, so no key is stored anywhere.

    python play_upload.py <package> <bundle.aab> <track name> <release notes file>
"""
import sys

import google.auth
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

package, aab, track_name, notes_file = sys.argv[1:5]
notes = open(notes_file, encoding="utf-8").read().strip()
if len(notes) > 500:
    sys.exit(f"Release notes are {len(notes)} characters; Play allows 500.")

creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/androidpublisher"])
edits = build("androidpublisher", "v3", credentials=creds, cache_discovery=False).edits()
edit_id = edits.insert(packageName=package, body={}).execute()["id"]

# The closed track's id must match exactly, so pick it from Play's own list instead of guessing.
tracks = [t["track"] for t in edits.tracks().list(packageName=package, editId=edit_id).execute().get("tracks", [])]
print("Tracks on Play:", tracks)
if track_name not in tracks:
    sys.exit(f"Track {track_name!r} not found on Play.")
language = edits.details().get(packageName=package, editId=edit_id).execute().get("defaultLanguage", "en-US")

bundle = edits.bundles().upload(packageName=package, editId=edit_id,
                                media_body=MediaFileUpload(aab, mimetype="application/octet-stream", resumable=True)).execute()
version = bundle["versionCode"]
print("Uploaded bundle, versionCode", version)

edits.tracks().update(packageName=package, editId=edit_id, track=track_name, body={
    "track": track_name,
    "releases": [{"versionCodes": [str(version)], "status": "completed",
                  "releaseNotes": [{"language": language, "text": notes}]}],
}).execute()
edits.commit(packageName=package, editId=edit_id).execute()
print(f"Released versionCode {version} to {track_name!r} with {language} release notes.")
