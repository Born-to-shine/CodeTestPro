import React from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { toggleTheme } from '../app/features/themeSlice';
import WbSunnyOutlinedIcon from '@mui/icons-material/WbSunnyOutlined'; // sun
import Brightness2Icon from '@mui/icons-material/Brightness2'; // moon
import WbSunnyIcon from '@mui/icons-material/WbSunny';  // filled sun, more solid
import LightModeIcon from '@mui/icons-material/LightMode';


const ThemeToggle = () => {
  const mode = useSelector((state) => state.theme.mode);
  const dispatch = useDispatch();
  const isDark = mode === 'dark';

  return (
    <div
      onClick={() => dispatch(toggleTheme())}
      style={{
        width: '51px',             // 64 * 0.8 ≈ 51
        height: '26px',            // 32 * 0.8 ≈ 26
        borderRadius: '999px',
        border: '1px solid black',
        backgroundColor: isDark ? '#fff' : '#232323',
        position: 'relative',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 6px',          // reduced from 8px
        boxSizing: 'border-box',
        transition: 'background-color 0.3s ease',
        userSelect: 'none',
      }}
    >
      {/* Sun icon on left */}
      <LightModeIcon
  style={{
    color: isDark ? '#fff' : 'transparent',
    fontSize: 15.8,
    transition: 'color 0.3s ease, filter 0.3s ease',
    position: 'relative',
    zIndex: 2,
    filter: isDark
      ? 'drop-shadow(0 0 2px black) drop-shadow(0 0 2px black)'
      : 'none',
  }}
/>




      {/* Moon icon on right, tilted */}
      <Brightness2Icon
        style={{
          color: '#fff',
          fontSize: 16,
          transition: 'color 0.3s ease',
          position: 'relative',
          zIndex: 2,
          transform: 'rotate(35deg)',
          WebkitTextStroke: '1px white',  // white border for moon
          textStroke: '1px white',
        }}
      />


      {/* White ball sliding left or right */}
      <div
        style={{
          position: 'absolute',
          top: 2,                   // reduced from 3
          left: isDark ? 27 : 2,    // 34 * 0.8 = 27.2, 3 * 0.8 = 2.4
          width: 21,                // 26 * 0.8 = 20.8
          height: 21,
          backgroundColor: '#fff',
          border: '2px solid #666',
          borderRadius: '50%',
          transition: 'left 0.3s ease-in-out',
          pointerEvents: 'none',
        }}
      />
    </div>
  );
};

export default ThemeToggle;
