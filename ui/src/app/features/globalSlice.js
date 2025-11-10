// app/features/globalSlice.js
import { createSlice } from '@reduxjs/toolkit';

const initialState = {
  user: null,
  loading: false,
  branches: [],
  codeDifferences: [],
  testSelectionResults: [],
  testType: 'Branch Test',
  funcCount: 0
};

const globalSlice = createSlice({
  name: 'global',
  initialState,
  reducers: {
    setUser(state, action) {
      state.user = action.payload;
    },
    setLoading(state, action) {
      state.loading = action.payload;
    },
    setBranches(state, action) {
      state.branches = action.payload;
    },
    setCodeDifferences(state, action) {
      state.codeDifferences = action.payload;
    },
    setTestSelectionResults(state, action) {
      state.testSelectionResults = action.payload
    },
    setTestType(state, action) {
      state.testType = action.payload
    },
    setFuncCount(state, action) {
      state.funcCount = action.payload
    },
  },
});

export const { setUser, setLoading, setBranches, setCodeDifferences, setTestSelectionResults, setTestType, setFuncCount } = globalSlice.actions;
export default globalSlice.reducer;
