import { useId } from 'react';
import PropTypes from 'prop-types';

export default function TaskRow({ completionControl, task }) {
  const titleId = useId();

  return (
    <li className="task-card">
      <div className="task-row">
        <label className="task-row-control">
          {completionControl(titleId)}
          <span id={titleId} className="task-title">
            {task.title}
          </span>
        </label>
        <span
          className={task.completed ? 'status-tag status-complete' : 'status-tag'}
        >
          <span aria-hidden="true">{task.completed ? '✓' : '○'}</span>
          {task.completed ? 'Complete' : 'Incomplete'}
        </span>
      </div>
    </li>
  );
}

TaskRow.propTypes = {
  completionControl: PropTypes.func.isRequired,
  task: PropTypes.shape({
    completed: PropTypes.bool.isRequired,
    id: PropTypes.string.isRequired,
    title: PropTypes.string.isRequired,
  }).isRequired,
};
