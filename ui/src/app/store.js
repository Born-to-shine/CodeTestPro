import { configureStore } from '@reduxjs/toolkit'
import themeReducer from './features/themeSlice'
import globalReducer from './features/globalSlice'

export const store = configureStore({
  reducer: {
    global: globalReducer,
    theme: themeReducer,
  },
})
