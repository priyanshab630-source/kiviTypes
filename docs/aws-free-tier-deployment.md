# DOR — AWS Free-Tier Hackathon Deployment Guide

This is the final deployment path used for the hackathon:

```text
Amplify Hosting (React frontend)
        |
        | HTTPS API calls
        v
Caddy on one EC2 free-tier instance
        |
        v
Docker Compose:
  frontend nginx API gateway :8080
  FastAPI backend :8000
  PostgreSQL :5432
  video worker
  scheduler
        |
        +-- local EBS media storage
        +-- Sarvam APIs
        +-- optional OpenAI image API
        +-- optional Replicate video API
```

No ECS, Fargate, ALB, NAT Gateway, RDS, ECR, S3 bucket, MinIO or Lightsail is required.

## 1. AWS resources

| Resource | Setting |
|---|---|
| Region | `ap-south-1` |
| EC2 AMI | Ubuntu 22.04 LTS |
| EC2 type | `t3.micro` or `t2.micro` |
| Root volume | 30 GB gp3 |
| Public IPv4 | Enabled |
| Security group inbound | SSH 22 from My IP, HTTP 80 from `0.0.0.0/0`, HTTPS 443 from `0.0.0.0/0` |
| Amplify | Existing frontend app |
| DNS | Existing domain or free `sslip.io` subdomains |
| Media | Local EBS volume |

## 2. Launch EC2

1. EC2 → Launch instance.
2. Name: `dor-hackathon`.
3. Ubuntu 22.04 LTS.
4. Instance type: `t3.micro` or `t2.micro`.
5. Key pair: create/download `Dor.pem`.
6. Network:
   - Auto-assign public IP: Enable.
   - Security group: create `dor-sg`.
   - SSH 22 from My IP.
   - HTTP 80 from `0.0.0.0/0`.
   - HTTPS 443 from `0.0.0.0/0`.
7. Storage: 30 GB gp3.
8. Launch and wait until running.

Do not stop/start the instance during the hackathon. The public IPv4 may change.

## 3. Connect to EC2

The easiest path is:

```text
EC2 → Instances → select instance → Connect → EC2 Instance Connect → Connect
```

This opens an Ubuntu terminal in the browser. No SSH key is needed.

If using SSH from Windows PowerShell:

```powershell
ssh -i C:\Users\Priyansha\Downloads\Dor.pem ubuntu@EC2_PUBLIC_IP
```

Windows key permission fix:

```powershell
takeown /f "C:\Users\Priyansha\Downloads\Dor.pem"
icacls "C:\Users\Priyansha\Downloads\Dor.pem" /inheritance:r
icacls "C:\Users\Priyansha\Downloads\Dor.pem" /grant:r "Priyansha:(R)"
icacls "C:\Users\Priyansha\Downloads\Dor.pem" /remove "PRIYANSHA\CodexSandboxUsers"
```

## 4. Install Docker, Caddy and swap

Inside the EC2 Ubuntu terminal:

```bash
sudo apt update
sudo apt install -y git docker.io docker-compose-v2 caddy
sudo usermod -aG docker ubuntu
newgrp docker
```

Add 2 GB swap because FFmpeg rendering needs memory:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Verify:

```bash
docker --version
docker compose version
caddy version
```

The script is available at `deploy/aws-free-tier/bootstrap-ec2.sh`.

## 5. Clone the repository

```bash
git clone https://github.com/priyanshab630-source/kiviTypes.git
cd kiviTypes
git pull origin main
```

If `git pull` is blocked by local Compose changes:

```bash
git restore -- docker-compose.yml
git pull origin main
```

## 6. Create `.env`

```bash
cp .env.example .env
nano .env
```

Use real values:

```env
ENVIRONMENT=production
DEBUG=false
RESET_TOKEN_ECHO=false
SECRET_KEY=replace-with-openssl-rand-hex-32

POSTGRES_USER=dor
POSTGRES_PASSWORD=UseAStrongAlphanumericPassword123
POSTGRES_DB=dor

PUBLIC_API_URL=https://api.EC2_PUBLIC_IP.sslip.io
FRONTEND_URL=https://kivitypes.amplify.app
CORS_ORIGINS=https://kivitypes.amplify.app

SARVAM_API_KEY=your-real-sarvam-key
SARVAM_STORY_MODEL=glm5.3-flash

ENABLE_INLINE_JOBS=false
ENABLE_SCHEDULER=false

# Optional paid providers
IMAGE_API_BASE_URL=https://api.openai.com/v1
IMAGE_API_KEY=your-openai-key
IMAGE_MODEL=gpt-image-2
IMAGE_SIZE=1024x1536

REPLICATE_API_TOKEN=your-replicate-token
REPLICATE_VIDEO_VERSION=your-exact-model-version
REPLICATE_VIDEO_IMAGE_KEY=image
REPLICATE_VIDEO_PROMPT_KEY=prompt
```

Generate a secret:

```bash
openssl rand -hex 32
```

Important:

- Use `https://` and no trailing slash in `FRONTEND_URL` and `CORS_ORIGINS`.
- Remove duplicate `FRONTEND_URL` or `CORS_ORIGINS` lines.
- Do not put real keys in `.env.example`.
- `S3_*` values are not required by the free-tier Compose file.
- `IMAGE_API_KEY` and Replicate values are optional. If they are blank, DOR uses the built-in storybook illustration engine.

## 7. Configure Caddy

```bash
sudo nano /etc/caddy/Caddyfile
```

Replace the default file with:

```caddyfile
api.EC2_PUBLIC_IP.sslip.io {
    reverse_proxy 127.0.0.1:8080
}
```

For the current instance the example domain is:

```caddyfile
api.13.232.209.120.sslip.io {
    reverse_proxy 127.0.0.1:8080
}
```

Save with `CTRL+O`, Enter, `CTRL+X`.

Reload:

```bash
sudo systemctl reload caddy
sudo systemctl status caddy
```

The Caddyfile is also available at `deploy/aws-free-tier/Caddyfile`.

## 8. Start the free-tier stack

Use `docker-compose.free.yml`, not the default `docker-compose.yml`.

```bash
cd ~/kiviTypes
docker compose -f docker-compose.free.yml up -d --build
docker compose -f docker-compose.free.yml ps
```

Check backend:

```bash
curl http://localhost:8080/health
```

Expected:

```json
{
  "status": "ok",
  "database": "ok",
  "sarvam_configured": true,
  "storage_backend": "local"
}
```

Check public API:

```bash
curl https://api.EC2_PUBLIC_IP.sslip.io/health
```

## 9. Deploy frontend on Amplify

In AWS Amplify Hosting:

- Repository: `priyanshab630-source/kiviTypes`
- Branch: `main`
- Root directory: `frontend`
- Build command: `npm ci && npm run build`
- Output directory: `dist`

Environment variable:

```env
VITE_API_URL=https://api.EC2_PUBLIC_IP.sslip.io
```

Do not put backend secrets in Amplify. Only `VITE_API_URL` is needed.

Redeploy the branch after changing the environment variable.

## 10. Verify the live flow

1. Open the Amplify URL.
2. Register two accounts.
3. Create a family and accept the invite.
4. Share a mood with a voice note.
5. Send a reaction from the second account.
6. Share My Day with a photo.
7. Generate a Storybook reel.
8. Add Bulbul voiceover.
9. Start Content Studio dubbing.
10. Approve the reel.
11. View the reel from the second account.
12. Check logs:

```bash
docker compose -f docker-compose.free.yml logs -f backend
docker compose -f docker-compose.free.yml logs -f video-worker
docker compose -f docker-compose.free.yml logs -f scheduler
```

The verification script is at `deploy/aws-free-tier/verify.sh`.

## 11. Troubleshooting

### CORS error on login

```bash
cd ~/kiviTypes
grep -E '^(FRONTEND_URL|CORS_ORIGINS)=' .env
```

They must be exactly:

```env
FRONTEND_URL=https://kivitypes.amplify.app
CORS_ORIGINS=https://kivitypes.amplify.app
```

Restart:

```bash
docker compose -f docker-compose.free.yml up -d --force-recreate backend
```

### HTTPS timeout

Check EC2 security group: HTTP 80 and HTTPS 443 must be open to `0.0.0.0/0`.

```bash
sudo systemctl status caddy
sudo journalctl -u caddy -n 50 --no-pager
```

### MinIO pull error

Do not use the default `docker-compose.yml`; use:

```bash
docker compose -f docker-compose.free.yml up -d --build
```

The free-tier file uses local EBS storage and has no MinIO service.

### Sarvam not configured

Check `.env` has a real `SARVAM_API_KEY`, then:

```bash
docker compose -f docker-compose.free.yml up -d --force-recreate backend video-worker scheduler
curl http://localhost:8080/health
```

### Video/voiceover/dubbing

- `IMAGE_API_KEY` and Replicate are optional. Without them, built-in storybook illustrations are used.
- Content Studio dubbing requires a voiceover first.
- Dubbing exports only the dubbed video MP4.
- OpenAI image credits and Content Studio usage are separate from AWS Free Tier.

## 12. Teardown after hackathon

1. Terminate the EC2 instance.
2. Delete its EBS volume if it is not deleted automatically.
3. Stop or delete the Amplify app if no longer needed.
4. Remove any domain records.
5. Keep the GitHub repository.

## 13. Free-tier cost notes

- EC2 t3.micro/t2.micro: 750 hours/month for 12 months on eligible accounts.
- 30 GB EBS: free-tier eligible.
- Amplify: existing app; free-tier limits apply.
- Local PostgreSQL/MinIO-free storage on EC2: no extra AWS charge.
- Sarvam, OpenAI and Replicate usage is separate and may be paid.
