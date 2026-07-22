export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#2E7D32', hover: '#256B29', active: '#1B4E20', tint: '#F1F9F1', 'tint-strong': '#E4F3E5' },
        secondary: { DEFAULT: '#F9A825', hover: '#D89A1E', tint: '#FEF6DC' },
        accent: '#66BB6A',
        success: { DEFAULT: '#43A047', tint: '#E4F3E5' },
        warning: { DEFAULT: '#FBC02D', tint: '#FEF6DC' },
        danger: { DEFAULT: '#E53935', hover: '#B7231C', tint: '#FDE7E6' },
        info: { DEFAULT: '#2563EB', tint: '#E4EEFC' },
        ink: { 900: '#1A2226', 800: '#263238', 600: '#4B5B60', 400: '#78868B', 300: '#9FADB2' },
        surface: { DEFAULT: '#FFFFFF', sunken: '#EEF2F0', app: '#F7F9F8' },
        line: { DEFAULT: '#E5E7EB', strong: '#CBD3D6' },
      },
      borderRadius: { sm: '6px', md: '8px', lg: '10px', xl: '12px', '2xl': '16px', pill: '100px' },
      boxShadow: {
        xs: '0 1px 2px rgba(26,34,38,0.05)',
        sm: '0 2px 6px rgba(26,34,38,0.06)',
        md: '0 8px 20px rgba(26,34,38,0.08)',
        lg: '0 16px 40px rgba(26,34,38,0.12)',
        focus: '0 0 0 3px rgba(46,125,50,0.18)',
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'Inter', 'sans-serif'],
        body: ['Inter', '"Plus Jakarta Sans"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      width: { sidebar: '264px' },
      maxWidth: { content: '1400px' },
    },
  },
  plugins: [],
};
