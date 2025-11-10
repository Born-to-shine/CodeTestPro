import React from 'react'
import Link from 'next/link'
import ResponsiveAppBar from '../components/layout/appbar'
import CQueryForm from '../components/CQueryForm'
import CompareSection from '../components/CompareSection'
import { useSelector, useDispatch } from 'react-redux';
import NLQueryForm from '../components/NLQueryForm'

export default function Home() {
  const testType = useSelector((state) => state.global.testType)

  return (
    <div>
      <ResponsiveAppBar>
        {testType == 'Branch Test' ?
          <CQueryForm /> :
          <NLQueryForm />
        }
        <CompareSection />
      </ResponsiveAppBar>
    </div>
  )
}
