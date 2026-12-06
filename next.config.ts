import type {NextConfig} from 'next';

const nextConfig: NextConfig = {
  // Required for Cloud Run: produces a self-contained server bundle in .next/standalone
  output: 'standalone',
  typescript: {
    // `tsc --noEmit` is clean; keep it that way (also enforced in CI).
    ignoreBuildErrors: false,
  },
  eslint: {
    ignoreDuringBuilds: true,
  },
  async headers() {
    // Baseline hardening served by the Next server itself (the firebase.json
    // headers are not on the live Cloud Run path). A site-wide CSP is tracked as a
    // follow-up: it needs nonce support for Next inline scripts + the Firebase
    // auth iframe/popups, and must be validated in a browser before shipping.
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'Strict-Transport-Security', value: 'max-age=63072000; includeSubDomains' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
    ];
  },
  images: {
    dangerouslyAllowSVG: true,
    contentDispositionType: 'attachment',
    // Note: this CSP applies only to next/image-rendered SVGs (sandbox context),
    // NOT to the site-wide Content-Security-Policy (set in firebase.json headers).
    contentSecurityPolicy: "default-src 'self'; script-src 'none'; sandbox;",
    remotePatterns: [
      // Firebase Storage — user avatars, uploaded assets
      {
        protocol: 'https',
        hostname: 'firebasestorage.googleapis.com',
        port: '',
        pathname: '/**',
      },
      {
        protocol: 'https',
        hostname: 'storage.googleapis.com',
        port: '',
        pathname: '/**',
      },
      // Google profile photos (OAuth sign-in avatars)
      {
        protocol: 'https',
        hostname: 'lh3.googleusercontent.com',
        port: '',
        pathname: '/**',
      },
      // Placeholder / mock image services
      {
        protocol: 'https',
        hostname: 'placehold.co',
        port: '',
        pathname: '/**',
      },
      {
        protocol: 'https',
        hostname: 'picsum.photos',
        port: '',
        pathname: '/**',
      },
    ],
  },
};

export default nextConfig;
