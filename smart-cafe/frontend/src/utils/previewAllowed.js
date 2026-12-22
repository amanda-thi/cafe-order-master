// Open in dev for layout work; production builds require a session unless explicitly enabled.
export const previewAllowed = import.meta.env.DEV || import.meta.env.VITE_PREVIEW_STAFF === 'true';
