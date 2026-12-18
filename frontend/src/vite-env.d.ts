/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" in the public demo build (Dockerfile.demo): shows the demo banner and welcome. */
  readonly VITE_DEMO?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
