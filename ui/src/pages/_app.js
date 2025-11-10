// _app.js
import { Provider, useSelector } from 'react-redux';
import { store } from '../app/store';
import { ThemeProvider, CssBaseline } from '@mui/material';
import { getTheme } from '../theme';
import ThemeSetter from '../components/ThemeSetter';

function InnerApp({ Component, pageProps }) {
  const mode = useSelector((state) => state.theme.mode);
  const theme = getTheme(mode);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <ThemeSetter />
      <Component {...pageProps} />
    </ThemeProvider>
  );
}

export default function App(props) {
  return (
    <Provider store={store}>
      <InnerApp {...props} />
    </Provider>
  );
}
