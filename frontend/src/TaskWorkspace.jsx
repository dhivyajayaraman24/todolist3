import { useCallback, useEffect, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import AddTaskForm from './AddTaskForm.jsx';
import TaskList from './TaskList.jsx';
import {
  isSessionLostError,
  listTasks,
  updateTaskCompletion,
} from './taskApi.js';

function replaceConfirmedTask(tasks, savedTask) {
  const taskExists = tasks.some((task) => task.id === savedTask.id);

  if (!taskExists) {
    return [...tasks, savedTask];
  }

  return tasks.map((task) => {
    if (task.id !== savedTask.id) {
      return task;
    }

    return savedTask;
  });
}

export default function TaskWorkspace({
  csrfToken,
  headingRef,
  onSessionLost,
  sessionVersion,
  signedInLabel,
}) {
  const [tasks, setTasks] = useState([]);
  const [loadStatus, setLoadStatus] = useState('loading');
  const [loadError, setLoadError] = useState('');
  const [completionStates, setCompletionStates] = useState({});
  const pendingCompletionIdsRef = useRef(new Set());
  const sessionVersionRef = useRef(sessionVersion);
  const confirmationVersionRef = useRef(0);

  useEffect(() => {
    sessionVersionRef.current = sessionVersion;
  }, [sessionVersion]);

  const applyConfirmedTask = useCallback((savedTask) => {
    confirmationVersionRef.current += 1;
    setTasks((currentTasks) => replaceConfirmedTask(currentTasks, savedTask));
    setCompletionStates((currentStates) => {
      if (!Object.hasOwn(currentStates, savedTask.id)) {
        return currentStates;
      }

      const remainingStates = { ...currentStates };
      delete remainingStates[savedTask.id];
      return remainingStates;
    });
    setLoadError('');
    setLoadStatus('ready');
  }, []);

  const reloadTasks = useCallback(async ({ showLoading = false } = {}) => {
    const requestedSessionVersion = sessionVersionRef.current;
    const requestedConfirmationVersion = confirmationVersionRef.current;

    if (showLoading) {
      setLoadStatus('loading');
    }
    setLoadError('');

    try {
      const loadedTasks = await listTasks();

      if (sessionVersionRef.current !== requestedSessionVersion) {
        return { applied: false, tasks: loadedTasks };
      }

      if (confirmationVersionRef.current === requestedConfirmationVersion) {
        setTasks(loadedTasks);
        setLoadError('');
        setLoadStatus('ready');
        return { applied: true, tasks: loadedTasks };
      }

      setLoadStatus('ready');
      return { applied: false, tasks: loadedTasks };
    } catch (caughtError) {
      if (sessionVersionRef.current === requestedSessionVersion) {
        setLoadError(caughtError.message);
        setLoadStatus('ready');
        if (isSessionLostError(caughtError)) {
          onSessionLost(caughtError.message);
        }
      }
      throw caughtError;
    }
  }, [onSessionLost]);

  useEffect(() => {
    let isMounted = true;

    reloadTasks({ showLoading: true }).catch(() => {
      if (!isMounted) {
        return;
      }
    });

    return () => {
      isMounted = false;
    };
  }, [reloadTasks]);

  const handleRetry = () => {
    reloadTasks({ showLoading: tasks.length === 0 }).catch(() => {});
  };

  const updateCompletionState = (taskId, nextState) => {
    setCompletionStates((currentStates) => ({
      ...currentStates,
      [taskId]: {
        ...currentStates[taskId],
        ...nextState,
      },
    }));
  };

  const reconcileCompletion = async (taskId, desiredCompleted) => {
    const { tasks: serverTasks } = await reloadTasks();
    const serverTask = serverTasks.find((task) => task.id === taskId);

    if (serverTask) {
      applyConfirmedTask(serverTask);
    }

    return serverTask?.completed === desiredCompleted;
  };

  const saveTaskCompletion = async (taskId, completed) => {
    if (pendingCompletionIdsRef.current.has(taskId)) {
      return;
    }

    const requestedSessionVersion = sessionVersionRef.current;
    pendingCompletionIdsRef.current.add(taskId);
    setLoadError('');
    updateCompletionState(taskId, {
      desiredCompleted: completed,
      error: '',
      isSaving: true,
    });

    try {
      const savedTask = await updateTaskCompletion({
        csrfToken,
        taskId,
        completed,
      });

      if (sessionVersionRef.current === requestedSessionVersion) {
        applyConfirmedTask(savedTask);
      }
    } catch (caughtError) {
      if (sessionVersionRef.current === requestedSessionVersion) {
        if (isSessionLostError(caughtError)) {
          onSessionLost(caughtError.message);
          return;
        }

        if (caughtError.uncertain) {
          try {
            const desiredStateConfirmed = await reconcileCompletion(
              taskId,
              completed,
            );
            if (desiredStateConfirmed) {
              return;
            }
          } catch (reconcileError) {
            if (isSessionLostError(reconcileError)) {
              onSessionLost(reconcileError.message);
              return;
            }
          }
        }

        updateCompletionState(taskId, {
          desiredCompleted: completed,
          error: caughtError.message,
          isSaving: false,
        });
      }
    } finally {
      pendingCompletionIdsRef.current.delete(taskId);
      if (sessionVersionRef.current === requestedSessionVersion) {
        setCompletionStates((currentStates) => {
          const currentState = currentStates[taskId];

          if (!currentState?.isSaving) {
            return currentStates;
          }

          return {
            ...currentStates,
            [taskId]: {
              ...currentState,
              isSaving: false,
            },
          };
        });
      }
    }
  };

  const handleTaskStatusChange = (taskId, completed) => {
    saveTaskCompletion(taskId, completed);
  };

  const handleRetryCompletion = (taskId) => {
    const completionState = completionStates[taskId];

    if (
      completionState
      && Object.hasOwn(completionState, 'desiredCompleted')
    ) {
      saveTaskCompletion(taskId, completionState.desiredCompleted);
    }
  };

  return (
    <section className="workspace-stack" aria-label="Private workspace">
      <header className="workspace-intro">
        <p className="eyebrow">Private workspace</p>
        <h1 id="app-title" ref={headingRef} tabIndex="-1">
          My tasks
        </h1>
        <p className="privacy-lead">
          Add the tasks you mean to keep, then review the confirmed saved list
          from this company account.
        </p>
        {signedInLabel && (
          <p className="signed-in-label">Signed in as {signedInLabel}</p>
        )}
      </header>

      <div className="workspace-grid">
        <section className="panel add-task-panel" aria-labelledby="add-task-title">
          <p className="eyebrow">New task</p>
          <h2 id="add-task-title">Add a task</h2>
          <AddTaskForm
            csrfToken={csrfToken}
            onReloadTasks={reloadTasks}
            onSessionLost={onSessionLost}
            onTaskConfirmed={applyConfirmedTask}
          />
        </section>
        <TaskList
          completionStates={completionStates}
          error={loadError}
          loadStatus={loadStatus}
          onRetry={handleRetry}
          onRetryCompletion={handleRetryCompletion}
          onTaskStatusChange={handleTaskStatusChange}
          tasks={tasks}
        />
      </div>
    </section>
  );
}

TaskWorkspace.propTypes = {
  csrfToken: PropTypes.string.isRequired,
  headingRef: PropTypes.shape({
    current: PropTypes.oneOfType([
      PropTypes.instanceOf(HTMLElement),
      PropTypes.oneOf([null]),
    ]),
  }).isRequired,
  onSessionLost: PropTypes.func.isRequired,
  sessionVersion: PropTypes.number.isRequired,
  signedInLabel: PropTypes.string,
};

TaskWorkspace.defaultProps = {
  signedInLabel: null,
};
