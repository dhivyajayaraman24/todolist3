import { useCallback, useEffect, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import PreviewSignIn from './PreviewSignIn.jsx';
import TaskWorkspace from './TaskWorkspace.jsx';
import Welcome from './Welcome.jsx';

const LOCAL_PREVIEW_HOSTS = new Set(['', '0.0.0.0', '127.0.0.1', 'localhost']);

export function localPreviewAccessEnabled(hostname = window.location.hostname) {
  return LOCAL_PREVIEW_HOSTS.has(hostname) || hostname.endsWith('.localhost');
}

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

function TopBar({
  isDarkTheme,
  onToggleTheme,
  onSignOut,
  isSigningOut,
  onFocusWorkspace,
  signedIn,
}) {
  return (
    <header className="top-bar">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <div className="brand-mark" aria-label="Simple To-Do List">
        <span aria-hidden="true">✓</span>
        <strong>Simple To-Do List</strong>
      </div>
      <nav className="top-actions" aria-label="Primary">
        {signedIn && (
          <button
            type="button"
            className="nav-button"
            aria-current="page"
            onClick={onFocusWorkspace}
          >
            My tasks
          </button>
        )}
        <button
          type="button"
          className="icon-button"
          aria-label={isDarkTheme ? 'Switch to light theme' : 'Switch to dark theme'}
          aria-pressed={isDarkTheme}
          onClick={onToggleTheme}
        >
          <span aria-hidden="true">{isDarkTheme ? '☀' : '☾'}</span>
        </button>
        {signedIn && (
          <button
            type="button"
            className="secondary-button"
            onClick={onSignOut}
            disabled={isSigningOut}
          >
            {isSigningOut ? 'Signing out' : 'Sign out'}
          </button>
        )}
      </nav>
    </header>
  );
}

TopBar.propTypes = {
  isDarkTheme: PropTypes.bool.isRequired,
  isSigningOut: PropTypes.bool.isRequired,
  onFocusWorkspace: PropTypes.func.isRequired,
  onSignOut: PropTypes.func.isRequired,
  onToggleTheme: PropTypes.func.isRequired,
  signedIn: PropTypes.bool.isRequired,
};

function SignedInShell({
  isDarkTheme,
  onSessionLost,
  onToggleTheme,
  session,
  sessionVersion,
}) {
  const [isSigningOut, setIsSigningOut] = useState(false);
  const headingRef = useRef(null);
  const logoutFormRef = useRef(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  const focusWorkspace = () => {
    headingRef.current?.focus();
  };

  const handleSignOut = () => {
    setIsSigningOut(true);
    logoutFormRef.current?.requestSubmit();
  };

  return (
    <div className="app-frame" data-theme={isDarkTheme ? 'dark' : 'light'}>
      <TopBar
        isDarkTheme={isDarkTheme}
        isSigningOut={isSigningOut}
        onFocusWorkspace={focusWorkspace}
        onSignOut={handleSignOut}
        onToggleTheme={onToggleTheme}
        signedIn
      />
      <form
        action="/auth/logout"
        hidden
        method="post"
        ref={logoutFormRef}
      >
        <input
          defaultValue={session.csrfToken}
          name="csrfToken"
          type="hidden"
        />
      </form>
      <main className="app-shell" id="main-content" aria-labelledby="app-title">
        {isSigningOut ? (
          <p role="status">Signing out...</p>
        ) : (
          <TaskWorkspace
            key={sessionVersion}
            csrfToken={session.csrfToken}
            headingRef={headingRef}
            onSessionLost={onSessionLost}
            sessionVersion={sessionVersion}
            signedInLabel={session.displayName}
          />
        )}
      </main>
    </div>
  );
}

SignedInShell.propTypes = {
  isDarkTheme: PropTypes.bool.isRequired,
  onSessionLost: PropTypes.func.isRequired,
  onToggleTheme: PropTypes.func.isRequired,
  session: PropTypes.shape({
    csrfToken: PropTypes.string.isRequired,
    displayName: PropTypes.string,
  }).isRequired,
  sessionVersion: PropTypes.number.isRequired,
};

function messageFromLocation() {
  const params = new URLSearchParams(window.location.search);
  const signInOutcome = params.get('signin');
  const signedOut = params.get('signedOut');

  if (signedOut === '1') {
    return 'You’re signed out.';
  }

  if (signInOutcome === 'denied') {
    return 'Your account is not in the pilot group yet.';
  }

  if (signInOutcome === 'canceled') {
    return 'Sign-in was canceled. You can try again.';
  }

  if (signInOutcome === 'failed') {
    return 'Sign-in could not be completed. Please try again.';
  }

  return '';
}

export default function App() {
  const [session, setSession] = useState(null);
  const [status, setStatus] = useState('loading');
  const [message, setMessage] = useState('');
  const [sessionVersion, setSessionVersion] = useState(0);
  const [isDarkTheme, setIsDarkTheme] = useState(false);
  const signInRef = useRef(null);
  const showPreviewSignIn = localPreviewAccessEnabled();

  const clearProviderQuery = useCallback(() => {
    if (window.location.search !== '') {
      window.history.replaceState(null, '', window.location.pathname);
    }
  }, []);

  const becomeSignedOut = useCallback((nextMessage = '') => {
    setSession(null);
    setSessionVersion((currentVersion) => currentVersion + 1);
    setMessage(nextMessage);
    setStatus('signed-out');
  }, []);

  const bootstrapSession = useCallback(async () => {
    setStatus('loading');
    setMessage('');

    try {
      const activeSession = await loadSession();
      if (activeSession) {
        setSession(activeSession);
        setSessionVersion((currentVersion) => currentVersion + 1);
        setStatus('signed-in');
        clearProviderQuery();
        return;
      }

      becomeSignedOut(messageFromLocation());
      clearProviderQuery();
    } catch (caughtError) {
      becomeSignedOut(caughtError.message);
      clearProviderQuery();
    }
  }, [becomeSignedOut, clearProviderQuery]);

  useEffect(() => {
    let isMounted = true;
    const restoreSession = async () => {
      try {
        const activeSession = await loadSession();
        if (!isMounted) {
          return;
        }

        if (activeSession) {
          setSession(activeSession);
          setSessionVersion((currentVersion) => currentVersion + 1);
          setStatus('signed-in');
        } else {
          becomeSignedOut(messageFromLocation());
        }
      } catch (caughtError) {
        if (isMounted) {
          becomeSignedOut(caughtError.message);
        }
      } finally {
        if (isMounted) {
          clearProviderQuery();
        }
      }
    };

    restoreSession();

    return () => {
      isMounted = false;
    };
  }, [becomeSignedOut, clearProviderQuery]);

  useEffect(() => {
    const revalidateOnShow = (event) => {
      if (event.persisted || document.visibilityState === 'visible') {
        bootstrapSession();
      }
    };

    window.addEventListener('pageshow', revalidateOnShow);
    return () => {
      window.removeEventListener('pageshow', revalidateOnShow);
    };
  }, [bootstrapSession]);

  useEffect(() => {
    if (status === 'signed-out' && message !== '') {
      signInRef.current?.focus();
    }
  }, [message, status]);

  const toggleTheme = () => {
    setIsDarkTheme((currentValue) => !currentValue);
  };

  if (status === 'loading') {
    return (
      <div className="app-frame" data-theme={isDarkTheme ? 'dark' : 'light'}>
        <main className="app-shell loading-shell" aria-busy="true">
          <p role="status">Opening your list...</p>
        </main>
      </div>
    );
  }

  if (status === 'signed-in' && session) {
    return (
      <SignedInShell
        isDarkTheme={isDarkTheme}
        onSessionLost={becomeSignedOut}
        onToggleTheme={toggleTheme}
        session={session}
        sessionVersion={sessionVersion}
      />
    );
  }

  return (
    <div className="app-frame" data-theme={isDarkTheme ? 'dark' : 'light'}>
      <TopBar
        isDarkTheme={isDarkTheme}
        isSigningOut={false}
        onFocusWorkspace={() => {}}
        onSignOut={() => {}}
        onToggleTheme={toggleTheme}
        signedIn={false}
      />
      <Welcome message={message} signInRef={signInRef}>
        {showPreviewSignIn ? (
          <PreviewSignIn error="" onSignedIn={bootstrapSession} />
        ) : null}
      </Welcome>
    </div>
  );
}
