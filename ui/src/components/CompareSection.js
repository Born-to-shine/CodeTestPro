import React from 'react'
import { useSelector } from 'react-redux'
import { CircularProgress, Box } from '@mui/material'
import CompareBlock from './CompareBlock'
import ResultBlock from './ResultsBlock'

export default function CompareSection() {
  const loading = useSelector((state) => state.global.loading)
  const codeDifferences = useSelector((state) => state.global.codeDifferences)
  const testSelectionResults = useSelector((state) => state.global.testSelectionResults)

  // if (loading) {
  //   return (
  //     <Box sx={{ width: '100%', display: 'flex', justifyContent: 'center', py: 4 }}>
  //       <CircularProgress />
  //     </Box>
  //   )
  // }

  return (
    <>
      {codeDifferences?.length > 0 &&
        <CompareBlock title="Branch Code Differences with Dependency" data={codeDifferences} />
      }
      {testSelectionResults?.length > 0 &&
        <ResultBlock />
      }
      {loading &&
        <Box sx={{ width: '100%', display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress />
        </Box>
      }
    </>

  )
}
