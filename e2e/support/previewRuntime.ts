export const previewCredentials = {
  email: 'preview.admin@buildiq.local',
  password: 'BuildIQ-preview-password-000',
  role: 'admin',
};

export const previewEnvironment = {
  APP_ENVIRONMENT: 'local_preview',
  PREVIEW_ACCESS_ENABLED: 'true',
  SHOW_LOGIN_CREDENTIALS: 'false',
  SEED_INITIAL_LOGIN: 'true',
  SEED_ADMIN_EMAIL: previewCredentials.email,
  SEED_ADMIN_PASSWORD: previewCredentials.password,
  SEED_ADMIN_ROLE: previewCredentials.role,
  SEED_ADMIN_FORCE_RESET: 'true',
};
