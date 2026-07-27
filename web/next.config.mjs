/** @type {import('next').NextConfig} */
const config = {
  // Emit a self-contained production server (.next/standalone) for the Docker image.
  // No effect on local `next dev` / `next start` (run.py).
  output: 'standalone',
}

export default config
