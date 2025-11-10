import React from 'react'
import {
  Box,
  Button
} from '@mui/material'
import { useTheme } from '@mui/material/styles'
import { useSelector, useDispatch } from 'react-redux';
import { fetchTestSelectionResultsForQuery } from '../../lib/api';
import { setBranches, setLoading, setCodeDifferences, setTestSelectionResults, setFuncCount } from '../app/features/globalSlice';
import { TextField } from '@mui/material'

export default function NLQueryForm() {
  const theme = useTheme()
  const [query, setQuery] = React.useState('')
  const dispatch = useDispatch();

  const handleSubmit = async () => {
    dispatch(setLoading(true));
    console.log('Query:', query)
    
    const test_results = await fetchTestSelectionResultsForQuery(query);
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
        <TextField
            label="Enter your query here..."
            variant="outlined"
            fullWidth
            size="small"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            sx={{
                borderRadius: '12px',
                '& .MuiOutlinedInput-root': {
                height: 50,
                borderRadius: 2
                },
            }}
        />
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
                  : '#00b3bb',
            },
          }}
          onClick={handleSubmit}
        >
          Submit
        </Button>
      </Box>
    </Box>
  )
}
