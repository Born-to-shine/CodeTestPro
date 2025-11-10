import * as React from 'react';
import { styled, useTheme } from '@mui/material/styles';
import Box from '@mui/material/Box';
import Drawer from '@mui/material/Drawer';
import CssBaseline from '@mui/material/CssBaseline';
import MuiAppBar from '@mui/material/AppBar';
import Toolbar from '@mui/material/Toolbar';
import Typography from '@mui/material/Typography';
import AdbIcon from '@mui/icons-material/Adb';
import Divider from '@mui/material/Divider';
import IconButton from '@mui/material/IconButton';
import Avatar from '@mui/material/Avatar';
import Tooltip from '@mui/material/Tooltip';
import Menu from '@mui/material/Menu';
import MenuItem from '@mui/material/MenuItem';
import Container from '@mui/material/Container';
import ThemeToggle from '../ThemeToggle';
import { useRouter } from 'next/router';
import { Button } from '@mui/material';
import { useSelector, useDispatch } from 'react-redux';
import { setCodeDifferences, setTestSelectionResults, setTestType } from '../../app/features/globalSlice';

const drawerWidth = 210;
const appBarHeight = 64;

const settings = [
  { name: 'Profile', route: '/profile' },
  { name: 'CTest', route: '/ctest' },
  { name: 'NLQuery', route: '/nlquery' }
];

const Main = styled('main', { shouldForwardProp: (prop) => prop !== 'open' })(
  ({ theme, open }) => ({
    flexGrow: 1,
    padding: theme.spacing(3),
    marginTop: appBarHeight,
    transition: theme.transitions.create(['margin', 'width'], {
      easing: theme.transitions.easing.sharp,
      duration: theme.transitions.duration.leavingScreen,
    }),
    marginLeft: '-200px',
    ...(open && {
      marginLeft: drawerWidth,
      transition: theme.transitions.create(['margin', 'width'], {
        easing: theme.transitions.easing.easeOut,
        duration: theme.transitions.duration.enteringScreen,
      }),
    }),
  })
);

const AppBar = styled(MuiAppBar)(({ theme }) => ({
  zIndex: theme.zIndex.drawer + 1,
  height: appBarHeight,
  justifyContent: 'center',
}));

export default function PersistentDrawerBelowAppBar({ children }) {
  const theme = useTheme();
  const [open, setOpen] = React.useState(false);
  const [anchorElUser, setAnchorElUser] = React.useState(null);
  const router = useRouter();
  const dispatch = useDispatch();

  const toggleDrawer = () => {
    setOpen(!open);
  };

  const handleOpenUserMenu = (event) => {
    setAnchorElUser(event.currentTarget);
  };

  const handleCloseUserMenu = () => {
    setAnchorElUser(null);
  };

  const handleTestTypeClick = (e) => {
    console.log("selected type: ", e.target.innerText)
    dispatch(setTestSelectionResults([]))
    dispatch(setCodeDifferences([]))
    dispatch(setTestType(e.target.innerText))
  }

  const backgroundColor = theme.palette.mode === 'dark' ? '#232323' : '#002677ff';

  return (
    <Box sx={{ display: 'flex' }}>
      <CssBaseline />

      {/* Fixed AppBar */}
      <AppBar position="fixed" sx={{ backgroundColor }}>
        <Container maxWidth="xl">
          <Toolbar disableGutters sx={{ minHeight: { xs: 60, sm: 60 }, justifyContent: 'space-between' }}>
            {/* Left: Logo and Title */}
            <Box sx={{ display: 'flex', alignItems: 'center', cursor: 'pointer' }} onClick={toggleDrawer}>
              {/* <AdbIcon sx={{ mr: 1 }} /> */}
              <Typography variant="h6" noWrap component="div" sx={{ color: 'white' }}>
                Test Suite Selector
              </Typography>
            </Box>

            {/* Right: Avatar & ThemeToggle */}
            <Box sx={{ flexGrow: 0, display: 'flex', alignItems: 'center', gap: 2 }}>
            {/* Clickable Text Links */}
            <Typography
              variant="body1"
              sx={{ cursor: 'pointer', color: 'white' }}
              onClick={handleTestTypeClick}
            >
              Branch Test
            </Typography>

            <Typography
              variant="body1"
              sx={{ cursor: 'pointer', color: 'white' }}
              onClick={handleTestTypeClick}
            >
              Query Test
            </Typography>

            {/* Avatar and Menu */}
            <Tooltip title="Open settings">
              <IconButton onClick={handleOpenUserMenu} sx={{ p: 0, ml: 1 }}>
                <Avatar alt="User" src="/static/images/avatar/2.jpg" />
              </IconButton>
            </Tooltip>
              <Menu
                sx={{ mt: '45px' }}
                anchorEl={anchorElUser}
                open={Boolean(anchorElUser)}
                onClose={handleCloseUserMenu}
                anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
                transformOrigin={{ vertical: 'top', horizontal: 'right' }}
              >
                {/* {settings.map(({ name, route }) => (
                  <MenuItem
                    key={name}
                    onClick={() => {
                      handleCloseUserMenu();
                      router.push(route);
                    }}
                  >
                    <Typography textAlign="center">{name}</Typography>
                  </MenuItem>
                ))} */}
                <Typography textAlign="center" sx={{ml: 2, mr: 2}}>{'Toggle Theme'}</Typography>
                <MenuItem key="themetoggle" sx={{ml: 4, mr: 2}}>
                  <ThemeToggle />
                </MenuItem>
              </Menu>
            </Box>
          </Toolbar>
        </Container>
      </AppBar>

      {/* Drawer slides below AppBar */}
      <Drawer
        variant="persistent"
        anchor="left"
        open={open}
        sx={{
          width: drawerWidth,
          flexShrink: 0,
          '& .MuiDrawer-paper': {
            width: drawerWidth,
            boxSizing: 'border-box',
            top: appBarHeight,
            backgroundColor: theme.palette.background.paper,
          },
        }}
      >
        <Divider />
        <Box sx={{ p: 2 }}>
          <Typography variant="body1">Sidebar content goes here</Typography>
        </Box>
      </Drawer>

      {/* Main content */}
      <Main open={open}>{children}</Main>
    </Box>
  );
}
