# Deploy on Google Cloud Run, with Gemini on Vertex AI

Same Dockerfile as Render (`Dockerfile`). Nothing here is tested yet on a live Google Cloud project.

## One-time setup (client's or our own project)
```bash
gcloud config set project YOUR_PROJECT
gcloud services enable run.googleapis.com aiplatform.googleapis.com cloudbuild.googleapis.com
gcloud run deploy legacyguard --source . --region us-central1 --allow-unauthenticated \
  --memory 2Gi --timeout 900 \
  --set-env-vars GEMINI_USE_VERTEX=1,GOOGLE_CLOUD_PROJECT=YOUR_PROJECT,GOOGLE_CLOUD_LOCATION=us-central1
```
Give the Cloud Run service account the Vertex AI User role (`roles/aiplatform.user`). Then no API key is needed.

## Notes
- `--timeout 900`: the generate loop can run for minutes.
- `--memory 2Gi`: GnuCOBOL and gcov run per test.
- Local SQLite lives in the container and resets on each deploy. Save results to Cloud Storage or Cloud SQL before relying on them.
- Test data stays in the client's project and region. Only open-source CardDemo code goes to the free tier.
