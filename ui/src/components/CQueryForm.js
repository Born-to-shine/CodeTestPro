import React from 'react'
import {
  Box,
  Button,
  MenuItem,
  Select,
  FormControl,
  InputLabel,
  Typography,
} from '@mui/material'
import { useTheme } from '@mui/material/styles'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import { useSelector, useDispatch } from 'react-redux';
import { useEffect, useState } from 'react';
import { fetchBranches, fetchCodeDifferences, fetchTestSelectionResults } from '../../lib/api';
import { setBranches, setLoading, setCodeDifferences, setTestSelectionResults, setFuncCount } from '../app/features/globalSlice';

export default function CQueryForm() {
  const theme = useTheme()
  const [sourceBranch, setSourceBranch] = React.useState('')
  const [targetBranch, setTargetBranch] = React.useState('')
  const dispatch = useDispatch();
  const branches = useSelector((state) => state.global.branches)

  useEffect(() => {
    async function load() {
      let local_branches = await fetchBranches();
      console.log("local_branches", local_branches);
      local_branches = local_branches.filter(b => b !== 'main' && b !== 'test1' && b!== 'test');
      dispatch(setBranches(local_branches));
    }
    load();
  }, []);

  const handleSubmit = async () => {
    dispatch(setCodeDifferences([]));
    dispatch(setTestSelectionResults([]));
    dispatch(setLoading(true));
    
    console.log('Source Branch:', sourceBranch)
    console.log('Target Branch:', targetBranch)

    const differences = await fetchCodeDifferences(sourceBranch, targetBranch);
    // const differences = JSON.parse('[{"file_path":"Objects/object.c", "functions": [{"code": "int\nPyObject_RichCompareBool(PyObject *v, PyObject *w, int op)\n{\n    PyObject *res;\n    int ok;\n\n    if (v == w) {\n        if (op == Py_EQ)\n            return 1;\n        else if (op == Py_NE)\n            return 0;\n    }\n\n    res = PyObject_RichCompare(v, w, op);\n    if (res == NULL)\n        return -1;\n    if (PyBool_Check(res))\n        ok = (res == Py_True);\n    else\n        ok = PyObject_IsTrue(res);\n    Py_DECREF(res);\n    return ok;\n}", "function": "PyObject_RichCompareBool", "function_id": "object.c::PyObject_RichCompareBool"}]}]'.replace(/\n/g, "\\n"))
    // console.log("differences", differences);
    dispatch(setCodeDifferences(differences));
    
    console.log("calling fetchTestSelectionResults")
    const test_results = await fetchTestSelectionResults(differences);
    console.log("test_results", test_results);
    dispatch(setTestSelectionResults(test_results));

    const funcCount = test_results
    ?.flatMap(res => res.results)
    .length;

    dispatch(setFuncCount(funcCount));

    dispatch(setLoading(false));
  }

  return (
    <Box
      sx={{
        width: '100%',
        px: 5,
        py: 4,
        // backgroundColor: theme.palette.background.paper,
        display: 'flex',
        alignItems: 'center',
        gap: 3,
        flexWrap: 'wrap',
      }}
    >
      <Box
        sx={{
          display: 'flex',
          flexGrow: 1,
          alignItems: 'center',
          gap: 2,
          flexBasis: '75%',
        }}
      >
        <FormControl fullWidth size="small">
          <InputLabel sx={{ justifyItems: "center"}}>Source Branch</InputLabel>
          <Select
            value={sourceBranch}
            label="Source Branch"
            onChange={(e) => setSourceBranch(e.target.value)}
            sx={{
              borderRadius: '12px',
              height: 50,
            }}
          >
            {branches.map((val, index) => (
              <MenuItem key={index} value={val}>
                {val}
              </MenuItem>
            ))}
          </Select>
        </FormControl>

        {/* Icon */}
        <SwapHorizIcon
          sx={{
            fontSize: 28,
            color: theme.palette.primary.main,
            mt: 1,
          }}
        />

        <FormControl fullWidth size="small">
          <InputLabel>Target Branch</InputLabel>
          <Select
            value={targetBranch}
            label="Target Branch"
            onChange={(e) => setTargetBranch(e.target.value)}
            sx={{
              borderRadius: '12px',
              height: 50,
            }}
          >
            <MenuItem value={'main'}>main</MenuItem>
          </Select>
        </FormControl>
      </Box>

      {/* Submit button */}
      <Box
        sx={{
          flexBasis: '10%',
          display: 'flex',
          justifyContent: 'flex-end',
        }}
      >
        <Button
          variant="contained"
          fullWidth
          sx={{
            height: 50,
            borderRadius: '12px',
            backgroundColor: theme.palette.primary.main,
            color: theme.palette.mode === 'dark' ? '#fff' : '#000',
            '&:hover': {
              backgroundColor:
                theme.palette.mode === 'dark'
                  ? '#6e6e6e'
                  : '#ce8736ff',
            },
          }}
          onClick={handleSubmit}
        >
          Compare
        </Button>
      </Box>
    </Box>
  )
}
