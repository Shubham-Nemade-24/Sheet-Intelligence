import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './Layout.css';

export default function Layout() {
    const { user, logout } = useAuth();
    const navigate = useNavigate();

    const handleLogout = () => {
        logout();
        navigate('/login');
    };

    const links = [
        { to: '/sheets', label: 'Sheets' },
        { to: '/upload', label: 'Upload' },
        { to: '/dashboard', label: 'Dashboard' },
        { to: '/chat', label: 'Chat' },
        { to: '/quality', label: 'Quality' },
        { to: '/activity', label: 'Activity' },
        { to: '/health', label: 'Health' },
    ];

    return (
        <>
            <header className="app-header">
                <div className="header-brand">
                    <span>Sheet Intelligence</span>
                </div>
                <nav className="header-nav">
                    {links.map((l) => (
                        <NavLink
                            key={l.to}
                            to={l.to}
                            className={({ isActive }) =>
                                `nav-link${isActive ? ' active' : ''}`
                            }
                        >
                            {l.label}
                        </NavLink>
                    ))}
                </nav>
                <div className="header-user">
                    <span className="user-badge">{user?.username}</span>
                    <button className="btn-icon" onClick={handleLogout} title="Sign out">
                        ⏻
                    </button>
                </div>
            </header>
            <main className="page-container">
                <Outlet />
            </main>
        </>
    );
}
