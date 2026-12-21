import { useEffect, useState } from 'react';
import PropTypes from 'prop-types';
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

async function loadTasks() {
  const response = await fetch('/api/v1/tasks', {
    cache: 'no-store',
    credentials: 'same-origin',
  });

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

function SignedInShell({ session, onSignedOut }) {
  const [tasks, setTasks] = useState([]);
  const [taskStatus, setTaskStatus] = useState('loading');
  const [newTitle, setNewTitle] = useState('');
  const [isSigningOut, setIsSigningOut] = useState(false);
  const [isAddingTask, setIsAddingTask] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let isMounted = true;

    loadTasks()
      .then((loadedTasks) => {
        if (isMounted) {
          setTasks(loadedTasks);
          setTaskStatus('ready');
        }
      })
      .catch((caughtError) => {
        if (isMounted) {
          setError(caughtError.message);
          setTaskStatus('ready');
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const handleAddTask = async (event) => {
    event.preventDefault();
    const title = newTitle.trim();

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

      if (!response.ok) {
        throw new Error('Task could not be saved.');
      }

      const savedTask = await response.json();
      setTasks((currentTasks) => [...currentTasks, savedTask]);
      setNewTitle('');
    } catch (caughtError) {
      setError(caughtError.message);
    } finally {
      setIsAddingTask(false);
    }
  };

  const handleTaskStatusChange = async (taskId, completed) => {
    setError('');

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

      if (!response.ok) {
        throw new Error('Task status could not be saved.');
      }

      const savedTask = await response.json();
      setTasks((currentTasks) => currentTasks.map((taskItem) => {
        if (taskItem.id !== savedTask.id) {
          return taskItem;
        }

        return savedTask;
      }));
    } catch (caughtError) {
      setError(caughtError.message);
    }
  };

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
        {taskStatus === 'loading' && <p>Loading tasks...</p>}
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
    </main>
  );
}

SignedInShell.propTypes = {
  session: PropTypes.shape({
    csrfToken: PropTypes.string.isRequired,
    displayName: PropTypes.string,
  }).isRequired,
  onSignedOut: PropTypes.func.isRequired,
};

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
