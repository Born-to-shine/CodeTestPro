import React, { useState } from 'react'
import {
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Box,
  Typography,
  List,
  ListItemButton,
  ListItemText,
} from '@mui/material'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import { useTheme } from '@mui/material/styles'
import { useSelector, useDispatch } from 'react-redux';

export default function ResultBlock({ title, data }) {
  const theme = useTheme()
  const testSelectionResults = useSelector((state) => state.global.testSelectionResults)
  const funcCount = useSelector((state) => state.global.funcCount)
  
  return (
    <Accordion
      defaultExpanded
      sx={{
        backgroundColor: theme.palette.background.paper,
        backgroundColor:
                theme.palette.mode === 'dark' ? '#1f1e1eff' : '#f1eeeeff',
        borderRadius: '12px',
        mb: 1,
        boxShadow: 'none',
        border: `1px solid ${theme.palette.divider}`,
      }}
    >
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>
        <Typography fontWeight={600}>{'Test Selection Results'}</Typography>
      </AccordionSummary>

      <AccordionDetails>
        <Box sx={{ mb: 2, p: 2, borderRadius: 2, backgroundColor:
            theme.palette.mode === 'dark' ? '#413f3fff' : '#ffffffff',overflowY: 'auto', maxHeight: 400,}}>
        <Typography variant="subtitle2" color="text.secondary" gutterBottom sx={{mb: 2}}>
            Suggested Python Test Files
        </Typography>
        {console.log(testSelectionResults)}
        {testSelectionResults?.map((res, idx) => (
          res.results.map((r, jdx) => (
            <Typography
              key={`${idx}-${jdx}`}
              variant="body2"
              sx={{ fontFamily: 'monospace', whiteSpace: 'pre-wrap', ml: 3, mb: 0.5 }}
            >
              {/* File Name:  */}
              {r.function_id.split("::")[0]} 
              {/* <br />
              Function Name: {r.function_id.split("::")[1]} */}
            </Typography>
          ))
        ))}
        </Box>
        </AccordionDetails>

    </Accordion>
  )
}
