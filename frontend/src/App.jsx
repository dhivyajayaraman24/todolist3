import { useCallback, useEffect, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import PreviewSignIn from './PreviewSignIn.jsx';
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

async function loadTasks() {
  const response = await fetch('/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
  });

  if (response.status === 401) {
    throw new Error('Your session ended. Sign in again to continue.');
  }

  if (!response.ok) {
    throw new Error('Tasks could not be loaded.');
  }

  return response.json();
}

function createTaskId() {
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID();
  }

  const bytes = Array.from({ length: 16 }, () => (
    Math.floor(Math.random() * 256)
  ));
  bytes[6] = (bytes[6] % 16) + 64;
  bytes[8] = (bytes[8] % 64) + 128;
  const hex = bytes.map((byte) => byte.toString(16).padStart(2, '0'));

  return [
    hex.slice(0, 4).join(''),
    hex.slice(4, 6).join(''),
    hex.slice(6, 8).join(''),
    hex.slice(8, 10).join(''),
    hex.slice(10, 16).join(''),
  ].join('-');
}

function TopBar({
  isDarkTheme,
  onToggleTheme,
  onSignOut,
  isSigningOut,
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
        {signedIn && <span aria-current="page">My tasks</span>}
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
  const [tasks, setTasks] = useState([]);
  const [taskStatus, setTaskStatus] = useState('loading');
  const [newTitle, setNewTitle] = useState('');
  const [isSigningOut, setIsSigningOut] = useState(false);
  const [isAddingTask, setIsAddingTask] = useState(false);
  const [pendingTaskIds, setPendingTaskIds] = useState([]);
  const [error, setError] = useState('');
  const headingRef = useRef(null);
  const logoutFormRef = useRef(null);
  const versionRef = useRef(sessionVersion);

  useEffect(() => {
    versionRef.current = sessionVersion;
  }, [sessionVersion]);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  useEffect(() => {
    const requestedVersion = sessionVersion;
    let isCurrent = true;

    loadTasks()
      .then((loadedTasks) => {
        if (isCurrent && versionRef.current === requestedVersion) {
          setTasks(loadedTasks);
          setTaskStatus('ready');
        }
      })
      .catch((caughtError) => {
        if (isCurrent && versionRef.current === requestedVersion) {
          setError(caughtError.message);
          setTaskStatus('ready');
          if (caughtError.message.startsWith('Your session ended')) {
            onSessionLost(caughtError.message);
          }
        }
      });

    return () => {
      isCurrent = false;
    };
  }, [onSessionLost, sessionVersion]);

  const handleAddTask = async (event) => {
    event.preventDefault();
    const title = newTitle.trim();
    const requestedVersion = versionRef.current;

    if (title === '') {
      setError('Enter a task title.');
      return;
    }

    setError('');
    setIsAddingTask(true);

    try {
      const response = await fetch('/api/v1/tasks', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': session.csrfToken,
        },
        body: JSON.stringify({
          id: createTaskId(),
          title,
        }),
      });

      if (response.status === 401) {
        throw new Error('Your session ended. Sign in again to continue.');
      }

      if (!response.ok) {
        throw new Error('Task could not be saved.');
      }

      const savedTask = await response.json();
      if (versionRef.current === requestedVersion) {
        setTasks((currentTasks) => [...currentTasks, savedTask]);
        setNewTitle('');
      }
    } catch (caughtError) {
      if (versionRef.current === requestedVersion) {
        setError(caughtError.message);
        if (caughtError.message.startsWith('Your session ended')) {
          onSessionLost(caughtError.message);
        }
      }
    } finally {
      if (versionRef.current === requestedVersion) {
        setIsAddingTask(false);
      }
    }
  };

  const handleTaskStatusChange = async (taskId, completed) => {
    const requestedVersion = versionRef.current;
    setError('');
    setPendingTaskIds((currentIds) => [...currentIds, taskId]);

    try {
      const response = await fetch(`/api/v1/tasks/${taskId}`, {
        method: 'PATCH',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': session.csrfToken,
        },
        body: JSON.stringify({ completed }),
      });

      if (response.status === 401) {
        throw new Error('Your session ended. Sign in again to continue.');
      }

      if (!response.ok) {
        throw new Error('Task status could not be saved.');
      }

      const savedTask = await response.json();
      if (versionRef.current === requestedVersion) {
        setTasks((currentTasks) => currentTasks.map((taskItem) => {
          if (taskItem.id !== savedTask.id) {
            return taskItem;
          }

          return savedTask;
        }));
      }
    } catch (caughtError) {
      if (versionRef.current === requestedVersion) {
        setError(caughtError.message);
        if (caughtError.message.startsWith('Your session ended')) {
          onSessionLost(caughtError.message);
        }
      }
    } finally {
      if (versionRef.current === requestedVersion) {
        setPendingTaskIds((currentIds) => (
          currentIds.filter((pendingId) => pendingId !== taskId)
        ));
      }
    }
  };

  const handleSignOut = () => {
    setError('');
    setTasks([]);
    setNewTitle('');
    setPendingTaskIds([]);
    setTaskStatus('loading');
    setIsAddingTask(false);
    setIsSigningOut(true);
    logoutFormRef.current?.requestSubmit();
  };

  return (
    <div className="app-frame" data-theme={isDarkTheme ? 'dark' : 'light'}>
      <TopBar
        isDarkTheme={isDarkTheme}
        isSigningOut={isSigningOut}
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
        <section className="workspace-grid" aria-label="Session ready">
          <aside className="account-panel">
            <p className="eyebrow">Signed in</p>
            <h2>{session.displayName ?? 'Pilot team member'}</h2>
            <p>Your tasks stay private to this verified company account.</p>
          </aside>
          <section className="panel task-panel">
            <div className="task-heading-row">
              <div>
                <p className="eyebrow">Private list</p>
                <h1 id="app-title" ref={headingRef} tabIndex="-1">
                  My tasks
                </h1>
              </div>
            </div>
            <form className="task-form" onSubmit={handleAddTask}>
              <label htmlFor="new-task-title">Task title</label>
              <div className="task-entry">
                <input
                  id="new-task-title"
                  name="title"
                  type="text"
                  autoComplete="off"
                  value={newTitle}
                  onChange={(event) => setNewTitle(event.target.value)}
                  required
                />
                <button type="submit" disabled={isAddingTask}>
                  {isAddingTask ? 'Adding' : 'Add task'}
                </button>
              </div>
            </form>
            {taskStatus === 'loading' && <p role="status">Loading tasks...</p>}
            {taskStatus === 'ready' && tasks.length === 0 && (
              <p>No tasks yet.</p>
            )}
            {tasks.length > 0 && (
              <ul className="task-list" aria-label="Saved tasks">
                {tasks.map((taskItem) => (
                  <li
                    className={taskItem.completed ? 'is-complete' : ''}
                    key={taskItem.id}
                  >
                    <label>
                      <input
                        type="checkbox"
                        checked={taskItem.completed}
                        disabled={pendingTaskIds.includes(taskItem.id)}
                        onChange={(event) => {
                          handleTaskStatusChange(
                            taskItem.id,
                            event.target.checked,
                          );
                        }}
                      />
                      <span>{taskItem.title}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
            {error !== '' && <p role="alert">{error}</p>}
          </section>
        </section>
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
