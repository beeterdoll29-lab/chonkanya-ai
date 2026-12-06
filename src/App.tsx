import Admission from './Admission'
import Admin from './Admin'
export default function App(){return window.location.pathname === '/admin' ? <Admin/> : <Admission/>}
