#!/usr/bin/env bash
set -euo pipefail

# ─── Configuration ───────────────────────────────────────────────────────
PROJECT="project-cf964f7d-d79b-4b69-81c"
REGION="us-central1"
REPO="clinical-qa"
SA_NAME="clinical-qa-run"
SA_EMAIL="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
REGISTRY="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}"

# Cloud Run service names
BACKEND_SERVICE="clinical-qa-backend"
FRONTEND_SERVICE="clinical-qa-frontend"

echo "═══════════════════════════════════════════════════════════"
echo "  Clinical QA System — GCP Cloud Run Deployment"
echo "═══════════════════════════════════════════════════════════"
echo "  Project:  ${PROJECT}"
echo "  Region:   ${REGION}"
echo "  Registry: ${REGISTRY}"
echo ""

# ─── 1. Artifact Registry ───────────────────────────────────────────────
echo "▶ [1/7] Creating Artifact Registry (if needed)..."
gcloud artifacts repositories describe "${REPO}" \
  --project="${PROJECT}" --location="${REGION}" &>/dev/null || \
gcloud artifacts repositories create "${REPO}" \
  --project="${PROJECT}" \
  --location="${REGION}" \
  --repository-format=docker \
  --description="Clinical QA System images"
echo "  ✓ Artifact Registry ready"

# ─── 2. Docker auth ─────────────────────────────────────────────────────
echo "▶ [2/7] Configuring Docker auth..."
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet
echo "  ✓ Docker auth configured"

# ─── 3. Service Account ─────────────────────────────────────────────────
echo "▶ [3/7] Setting up service account..."
gcloud iam service-accounts describe "${SA_EMAIL}" \
  --project="${PROJECT}" &>/dev/null || \
gcloud iam service-accounts create "${SA_NAME}" \
  --project="${PROJECT}" \
  --display-name="Clinical QA Cloud Run SA"

# Grant Vertex AI access
gcloud projects add-iam-policy-binding "${PROJECT}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/aiplatform.user" \
  --quiet &>/dev/null
echo "  ✓ Service account ready with Vertex AI access"

# ─── 4. Build & push backend ────────────────────────────────────────────
echo "▶ [4/7] Building backend image..."
docker build \
  --platform linux/amd64 \
  -t "${REGISTRY}/${BACKEND_SERVICE}:latest" \
  -f Dockerfile \
  .
echo "  Pushing..."
docker push "${REGISTRY}/${BACKEND_SERVICE}:latest"
echo "  ✓ Backend image pushed"

# ─── 5. Deploy backend ──────────────────────────────────────────────────
echo "▶ [5/7] Deploying backend to Cloud Run..."
gcloud run deploy "${BACKEND_SERVICE}" \
  --project="${PROJECT}" \
  --region="${REGION}" \
  --image="${REGISTRY}/${BACKEND_SERVICE}:latest" \
  --service-account="${SA_EMAIL}" \
  --allow-unauthenticated \
  --min-instances=0 \
  --max-instances=3 \
  --memory=1Gi \
  --cpu=1 \
  --timeout=120 \
  --set-env-vars="VERTEX_PROJECT=${PROJECT},VERTEX_LOCATION=${REGION},GEMINI_MODEL=gemini-2.5-flash,CORS_ORIGINS=[\"*\"],LOG_LEVEL=INFO,DATABASE_URL=sqlite+aiosqlite:///./clinical_qa.db" \
  --quiet

BACKEND_URL=$(gcloud run services describe "${BACKEND_SERVICE}" \
  --project="${PROJECT}" --region="${REGION}" \
  --format="value(status.url)")
echo "  ✓ Backend deployed: ${BACKEND_URL}"

# ─── 6. Build & push frontend ───────────────────────────────────────────
echo "▶ [6/7] Building frontend image..."
docker build \
  --platform linux/amd64 \
  -t "${REGISTRY}/${FRONTEND_SERVICE}:latest" \
  -f Dockerfile.frontend \
  --build-arg "VITE_API_URL=${BACKEND_URL}" \
  .
echo "  Pushing..."
docker push "${REGISTRY}/${FRONTEND_SERVICE}:latest"
echo "  ✓ Frontend image pushed"

# ─── 7. Deploy frontend ─────────────────────────────────────────────────
echo "▶ [7/7] Deploying frontend to Cloud Run..."
gcloud run deploy "${FRONTEND_SERVICE}" \
  --project="${PROJECT}" \
  --region="${REGION}" \
  --image="${REGISTRY}/${FRONTEND_SERVICE}:latest" \
  --allow-unauthenticated \
  --min-instances=0 \
  --max-instances=2 \
  --memory=256Mi \
  --cpu=1 \
  --quiet

FRONTEND_URL=$(gcloud run services describe "${FRONTEND_SERVICE}" \
  --project="${PROJECT}" --region="${REGION}" \
  --format="value(status.url)")
echo "  ✓ Frontend deployed: ${FRONTEND_URL}"

# ─── Done ────────────────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  Deployment Complete!"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "  Frontend: ${FRONTEND_URL}"
echo "  Backend:  ${BACKEND_URL}"
echo "  API Docs: ${BACKEND_URL}/docs"
echo "  Health:   ${BACKEND_URL}/api/v1/health"
echo ""
