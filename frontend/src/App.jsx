import { useEffect, useState } from 'react';
import PreviewSignIn from './PreviewSignIn.jsx';

async function loadSession() {
  const response = await fetch('/api/v1/session', {
    cache: 'no-store',
    credentials: 'same-origin',
  });

  if (response.status === 401) {
    return null;
  }

  if (!response.ok) {
    throw new Error('Session check failed.');
  }

  return response.json();
}

function SignedInShell({ session, onSignedOut }) {
  const [isSigningOut, setIsSigningOut] = useState(false);
  const [error, setError] = useState('');

  const handleSignOut = async () => {
    setError('');
    setIsSigningOut(true);

    try {
      const response = await fetch('/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'X-CSRF-Token': session.csrfToken,
        },
      });

      if (!response.ok) {
        throw new Error('Sign-out failed.');
      }

      onSignedOut();
    } catch (caughtError) {
      setError(caughtError.message);
    } finally {
      setIsSigningOut(false);
    }
  };

  return (
    <main className="app-shell" aria-labelledby="app-title">
      <header className="shell-header">
        <div>
          <p className="eyebrow">Private list</p>
          <h1 id="app-title">Simple To-Do List</h1>
        </div>
        <button type="button" onClick={handleSignOut} disabled={isSigningOut}>
          {isSigningOut ? 'Signing out' : 'Sign out'}
        </button>
      </header>
      <section className="panel" aria-label="Session ready">
        <h2>{session.displayName ?? 'Signed in'}</h2>
        <p>Your saved tasks will appear here when task storage is enabled.</p>
        {error !== '' && <p role="alert">{error}</p>}
      </section>
    </main>
  );
}

export default function App() {
  const [session, setSession] = useState(null);
  const [status, setStatus] = useState('loading');
  const [error, setError] = useState('');

  const bootstrapSession = async () => {
    setStatus('loading');
    setError('');

    try {
      const activeSession = await loadSession();
      setSession(activeSession);
      setStatus(activeSession ? 'signed-in' : 'signed-out');
    } catch (caughtError) {
      setError(caughtError.message);
      setStatus('signed-out');
    }
  };

  useEffect(() => {
    let isMounted = true;

    loadSession()
      .then((activeSession) => {
        if (isMounted) {
          setSession(activeSession);
          setStatus(activeSession ? 'signed-in' : 'signed-out');
        }
      })
      .catch((caughtError) => {
        if (isMounted) {
          setError(caughtError.message);
          setStatus('signed-out');
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  if (status === 'loading') {
    return (
      <main className="app-shell" aria-busy="true">
        <p>Opening your list...</p>
      </main>
    );
  }

  if (status === 'signed-in' && session) {
    return (
      <SignedInShell
        session={session}
        onSignedOut={() => {
          setSession(null);
          setStatus('signed-out');
        }}
      />
    );
  }

  return (
    <PreviewSignIn
      error={error}
      onSignedIn={bootstrapSession}
    />
  );
}
