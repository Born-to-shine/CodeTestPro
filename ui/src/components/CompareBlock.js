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

export default function CompareBlock({ title, data }) {
  const theme = useTheme()
  const [selectedFile, setSelectedFile] = useState(data?.[0]?.['functions'])
  
  return (
    <Accordion
      defaultExpanded
      sx={{
        // backgroundColor: theme.palette.background.paper,
        backgroundColor:
                theme.palette.mode === 'dark' ? '#1f1e1eff' : '#f3f1f1ff',
        borderRadius: '12px',
        mb: 1,
        boxShadow: 'none',
        border: `1px solid ${theme.palette.divider}`,
        opacity: 1
      }}
    >
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>
        <Typography fontWeight={600}>{title}</Typography>
      </AccordionSummary>

      <AccordionDetails>
        <Box
          sx={{
            display: 'flex',
            gap: 2,
            minHeight: 300,
          }}
        >
          {/* Left: File List */}
          <Box
            sx={{
              flexBasis: '25%',
              borderRight: `1px solid ${theme.palette.divider}`,
              overflowY: 'auto',
            }}
          >
            <List disablePadding>
              {data && data?.map((diff, idx) => (
                <ListItemButton
                    key={idx}
                    // selected={diff['functions'] === selectedFile}
                    onClick={() => setSelectedFile(diff['functions'])}
                    sx={{
                        borderRadius: 1,
                        ...(diff['functions'] === selectedFile && {
                        backgroundColor: '#dbdadaff', // ← light grey, replace as needed
                        '&:hover': {
                            backgroundColor: '#ffffffff',
                        },
                        }),
                    }}
                    >
                     <ListItemText > {diff['file_path']} </ListItemText>
                </ListItemButton>
              ))}
            </List>
          </Box>

          {/* Right: Code Preview */}
          <Box
            sx={{
              flexBasis: '75%',
              px: 2,
              overflowX: 'auto',
              overflowY: 'auto', // Enables vertical scroll
              maxHeight: 400, // Set your desired max height (in px or any unit)
              backgroundColor:
                theme.palette.mode === 'dark' ? '#413f3fff' : '#ffffffff',
              borderRadius: 2,
              fontFamily: 'monospace',
              whiteSpace: 'pre-wrap',
              fontSize: 14,
              py: 2,
            }}
          >
            {selectedFile?.map((func, idx) => (
              <Box key={idx} mt={2}>
                <div>
                  Function {idx + 1}: <strong>{func['function']}</strong>
                </div>
                <Box mt={1} sx={{ padding: 2, borderRadius: 1 }}>
                  <pre style={{ margin: 0, fontSize: '0.85rem', fontFamily: 'monospace' }}>
                    <code>{func['code']}</code>
                  </pre>
                </Box>
              </Box>
            ))}
          </Box>
        </Box>
      </AccordionDetails>
    </Accordion>
  )
}
