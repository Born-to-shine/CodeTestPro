import React, { useEffect } from 'react';
import { useSelector } from 'react-redux';

const ThemeSetter = () => {
  const mode = useSelector(state => state.theme.mode);

  useEffect(() => {
    console.log("Theme changed to:", mode);
    document.documentElement.setAttribute('data-theme', mode);
  }, [mode]);
  return null; // no UI, just side effect
};

export default ThemeSetter;
