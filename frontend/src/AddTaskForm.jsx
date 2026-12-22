import { useId, useRef, useState } from 'react';
import PropTypes from 'prop-types';
import {
  createTask,
  createTaskId,
  isSessionLostError,
  listTasks,
} from './taskApi.js';

const RETRY_MESSAGE = 'Couldn’t save the task. Your title is still here. Try again.';

export default function AddTaskForm({
  csrfToken,
  onSessionLost,
  onTaskConfirmed,
  onTasksReconciled,
}) {
  const [title, setTitle] = useState('');
  const [error, setError] = useState('');
  const [announcement, setAnnouncement] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const inputRef = useRef(null);
  const draftRef = useRef({ id: '', normalizedTitle: '' });
  const titleId = useId();
  const errorId = useId();

  const restoreFocus = () => {
    window.setTimeout(() => {
      inputRef.current?.focus();
    }, 0);
  };

  const resolveDraft = (normalizedTitle) => {
    if (draftRef.current.normalizedTitle !== normalizedTitle) {
      draftRef.current = {
        id: createTaskId(),
        normalizedTitle,
      };
    }
    return draftRef.current;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const normalizedTitle = title.trim();

    if (normalizedTitle === '') {
      setAnnouncement('');
      setError('Enter a task title.');
      restoreFocus();
      return;
    }

    const draft = resolveDraft(normalizedTitle);
    setError('');
    setAnnouncement('');
    setIsSaving(true);

    try {
      const savedTask = await createTask({
        csrfToken,
        id: draft.id,
        title: normalizedTitle,
      });
      onTaskConfirmed(savedTask);
      draftRef.current = { id: '', normalizedTitle: '' };
      setTitle('');
      setAnnouncement('Task added.');
    } catch (errorResponse) {
      if (isSessionLostError(errorResponse)) {
        onSessionLost(errorResponse.message);
        return;
      }

      if (errorResponse.uncertain) {
        try {
          const serverTasks = await listTasks();
          const matchedTask = serverTasks.find((taskItem) => (
            taskItem.id === draft.id && taskItem.title === normalizedTitle
          ));
          if (matchedTask) {
            onTasksReconciled(serverTasks);
            draftRef.current = { id: '', normalizedTitle: '' };
            setTitle('');
            setAnnouncement('Task added.');
            return;
          }
        } catch (reconcileError) {
          if (isSessionLostError(reconcileError)) {
            onSessionLost(reconcileError.message);
            return;
          }
        }
      }

      setError(RETRY_MESSAGE);
      restoreFocus();
    } finally {
      setIsSaving(false);
    }
  };

  const handleTitleChange = (event) => {
    setTitle(event.target.value);
    if (error !== '') {
      setError('');
    }
    if (announcement !== '') {
      setAnnouncement('');
    }
  };

  return (
    <form
      className="task-form"
      onSubmit={handleSubmit}
      aria-busy={isSaving}
      noValidate
    >
      <label htmlFor={titleId}>Task title (required)</label>
      <input
        id={titleId}
        name="title"
        type="text"
        autoComplete="off"
        placeholder="e.g. Send meeting recap"
        value={title}
        readOnly={isSaving}
        aria-invalid={error !== ''}
        aria-describedby={error !== '' ? errorId : undefined}
        ref={inputRef}
        onChange={handleTitleChange}
      />
      {error !== '' && (
        <p id={errorId} className="field-error" role="alert">
          {error}
        </p>
      )}
      <button className="primary-task-button" type="submit" disabled={isSaving}>
        <span aria-hidden="true">+</span>
        {isSaving ? 'Saving task…' : 'Add task'}
      </button>
      <p className="sr-only" role="status">
        {announcement}
      </p>
    </form>
  );
}

AddTaskForm.propTypes = {
  csrfToken: PropTypes.string.isRequired,
  onSessionLost: PropTypes.func.isRequired,
  onTaskConfirmed: PropTypes.func.isRequired,
  onTasksReconciled: PropTypes.func.isRequired,
};
