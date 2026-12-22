import { useId } from 'react';
import PropTypes from 'prop-types';

export default function TaskRow({
  completionError,
  isCompletionPending,
  onRetryCompletion,
  onTaskStatusChange,
  task,
}) {
  const titleId = useId();
  const errorId = useId();
  const statusId = useId();
  const statusText = task.completed ? 'Complete' : 'Incomplete';

  return (
    <li
      className={task.completed ? 'task-card task-card-complete' : 'task-card'}
      aria-busy={isCompletionPending}
    >
      <div className="task-row">
        <div className="task-row-control">
          <button
            type="button"
            className="task-toggle"
            aria-label={`Toggle completion for ${task.title}`}
            aria-describedby={
              completionError !== '' ? `${statusId} ${errorId}` : statusId
            }
            aria-disabled={isCompletionPending}
            aria-pressed={task.completed}
            onClick={() => {
              if (!isCompletionPending) {
                onTaskStatusChange(task.id, !task.completed);
              }
            }}
          >
            <span aria-hidden="true">{task.completed ? '✓' : ''}</span>
          </button>
          <span id={titleId} className="task-title">
            {task.title}
          </span>
        </div>
        <span
          id={statusId}
          className={task.completed ? 'status-tag status-complete' : 'status-tag'}
        >
          <span aria-hidden="true">{task.completed ? '✓' : '○'}</span>
          {statusText}
          {isCompletionPending && (
            <span className="saving-status" role="status">Saving…</span>
          )}
        </span>
      </div>
      {completionError !== '' && (
        <div className="task-retry" role="alert">
          <p id={errorId}>{completionError}</p>
          <button
            type="button"
            className="secondary-button"
            onClick={() => {
              if (!isCompletionPending) {
                onRetryCompletion(task.id);
              }
            }}
          >
            Retry
          </button>
        </div>
      )}
    </li>
  );
}

TaskRow.propTypes = {
  completionError: PropTypes.string.isRequired,
  isCompletionPending: PropTypes.bool.isRequired,
  onRetryCompletion: PropTypes.func.isRequired,
  onTaskStatusChange: PropTypes.func.isRequired,
  task: PropTypes.shape({
    completed: PropTypes.bool.isRequired,
    id: PropTypes.string.isRequired,
    title: PropTypes.string.isRequired,
  }).isRequired,
};
