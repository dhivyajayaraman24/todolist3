import PropTypes from 'prop-types';
import TaskRow from './TaskRow.jsx';

export default function TaskList({
  error,
  loadStatus,
  onRetry,
  onTaskStatusChange,
  pendingTaskIds,
  tasks,
}) {
  const incompleteCount = tasks.filter((task) => !task.completed).length;
  const completeCount = tasks.length - incompleteCount;

  return (
    <section
      className="panel saved-task-panel"
      aria-labelledby="saved-tasks-title"
    >
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Confirmed list</p>
          <h2 id="saved-tasks-title">Saved tasks</h2>
        </div>
        {tasks.length > 0 && (
          <p className="task-count">
            {incompleteCount} incomplete · {completeCount} complete
          </p>
        )}
      </div>

      {loadStatus === 'loading' && (
        <p className="state-message" role="status">Loading tasks...</p>
      )}

      {error !== '' && (
        <div className="inline-alert" role="alert">
          <p>{error}</p>
          <button type="button" className="secondary-button" onClick={onRetry}>
            Retry
          </button>
        </div>
      )}

      {loadStatus === 'ready' && error === '' && tasks.length === 0 && (
        <div className="empty-state">
          <h3>No tasks yet</h3>
          <p>Add a title to save your first task.</p>
        </div>
      )}

      {tasks.length > 0 && (
        <ul className="task-list" aria-label="Saved tasks">
          {tasks.map((task) => (
            <TaskRow
              key={task.id}
              task={task}
              completionControl={(labelledBy) => (
                <input
                  type="checkbox"
                  checked={task.completed}
                  disabled={pendingTaskIds.includes(task.id)}
                  aria-labelledby={labelledBy}
                  onChange={(event) => {
                    onTaskStatusChange(task.id, event.target.checked);
                  }}
                />
              )}
            />
          ))}
        </ul>
      )}
    </section>
  );
}

const taskShape = PropTypes.shape({
  completed: PropTypes.bool.isRequired,
  id: PropTypes.string.isRequired,
  title: PropTypes.string.isRequired,
});

TaskList.propTypes = {
  error: PropTypes.string.isRequired,
  loadStatus: PropTypes.oneOf(['loading', 'ready']).isRequired,
  onRetry: PropTypes.func.isRequired,
  onTaskStatusChange: PropTypes.func.isRequired,
  pendingTaskIds: PropTypes.arrayOf(PropTypes.string).isRequired,
  tasks: PropTypes.arrayOf(taskShape).isRequired,
};
