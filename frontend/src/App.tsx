import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { About } from './routes/About'
import { PetugasInbox } from './routes/PetugasInbox'
import { PublicHome } from './routes/PublicHome'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<PublicHome />} />
        <Route path="/tentang" element={<About />} />
        <Route path="/d/:token" element={<PetugasInbox />} />
        <Route path="*" element={<PublicHome />} />
      </Routes>
    </BrowserRouter>
  )
}
