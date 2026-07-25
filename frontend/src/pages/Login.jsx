import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { login } from '../api/auth';
import { useAuthStore } from '../store/authStore';

function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const setSession = useAuthStore((s) => s.setSession);
  const navigate = useNavigate();

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await login(email, password);
      setSession(data.user, data.access_token);
      navigate('/dashboard');
    } catch (err) {
      setError(err.response?.data?.error?.message || 'Đăng nhập thất bại, vui lòng thử lại');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-4">
      <form onSubmit={handleSubmit} className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm flex flex-col gap-5">
        <div className="text-center mb-2">
          <div className="text-2xl font-display font-extrabold text-primary">FUWA AMS</div>
          <div className="text-sm text-ink-400 mt-1">Đăng nhập quản trị</div>
        </div>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-ink-400">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="px-3 py-2.5 rounded-lg border border-line text-sm outline-none focus:border-primary focus:shadow-focus"
          />
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-ink-400">Mật khẩu</span>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="px-3 py-2.5 rounded-lg border border-line text-sm outline-none focus:border-primary focus:shadow-focus"
          />
        </label>
        {error && <div className="text-sm text-danger">{error}</div>}
        <button
          type="submit"
          disabled={loading}
          className="bg-primary hover:bg-primary-hover disabled:bg-surface-sunken disabled:text-ink-400 text-white font-semibold text-sm rounded-lg py-2.5 shadow-sm transition-colors"
        >
          {loading ? 'Đang đăng nhập...' : 'Đăng nhập'}
        </button>
      </form>
    </div>
  );
}

export default Login;
