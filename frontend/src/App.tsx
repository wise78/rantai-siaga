import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { About } from './routes/About'
import { BpbdDashboard } from './routes/BpbdDashboard'
import { PetugasAdmin } from './routes/PetugasAdmin'
import { PetugasInbox, PetugasLanding } from './routes/PetugasInbox'
import { PublicHome } from './routes/PublicHome'
import { ReportPage } from './routes/Report'
import { Toa } from './routes/Toa'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<PublicHome />} />
        <Route path="/tentang" element={<About />} />
        <Route path="/bpbd" element={<BpbdDashboard />} />
        <Route path="/d" element={<PetugasLanding />} />
        <Route path="/d/:token" element={<PetugasInbox />} />
        <Route path="/d/:token/toa/:deliveryId" element={<Toa />} />
        <Route path="/bpbd/petugas" element={<PetugasAdmin />} />
        <Route path="/bpbd/laporan/:eventId" element={<ReportPage />} />
        <Route path="*" element={<PublicHome />} />
      </Routes>
    </BrowserRouter>
  )
}
