import { createRoot } from 'react-dom/client'
import '@fontsource-variable/mona-sans/wdth.css' // Mona Sans, widths 75-125%, weights 200-900 (SIL Open Font License)
import '@fontsource/oswald/400.css'
import '@fontsource/oswald/500.css'
import './styles.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(<App />)
