// theme.js
import { createTheme } from '@mui/material/styles';

export const getTheme = (mode) =>
  createTheme({
    palette: {
      mode,
      ...(mode === 'light'
        ? {
            primary: { main: '#ff926eff' }, //ff926eff
            background: {
              default: '#ffffffff',  // Lightest tint of #00C4CC
              paper: '#E0FBFC',
            },
          }
        : {
            background: {
              default: '#121212',
              paper: '#525151ff',
            },
            primary: { main: '#4e4e4eff' },
          }),
    },
  });
