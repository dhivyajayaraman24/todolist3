export class TaskApiError extends Error {
  constructor(message, options = {}) {
    super(message);
    this.name = 'TaskApiError';
    this.status = options.status ?? 0;
    this.sessionLost = options.sessionLost ?? false;
    this.uncertain = options.uncertain ?? false;
  }
}

export function createTaskId() {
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

export function isSessionLostError(error) {
  return error instanceof TaskApiError && error.sessionLost;
}

async function parseTaskResponse(response, failureMessage) {
  if (response.status === 401) {
    throw new TaskApiError(
      'Your session ended. Sign in again to continue.',
      { status: 401, sessionLost: true },
    );
  }

  if (!response.ok) {
    throw new TaskApiError(failureMessage, { status: response.status });
  }

  return response.json();
}

export async function listTasks() {
  let response;
  try {
    response = await fetch('/api/v1/tasks', {
      cache: 'no-store',
      credentials: 'same-origin',
    });
  } catch {
    throw new TaskApiError('Tasks could not be loaded.', {
      uncertain: true,
    });
  }

  return parseTaskResponse(response, 'Tasks could not be loaded.');
}

export async function createTask({ csrfToken, id, title }) {
  let response;
  try {
    response = await fetch('/api/v1/tasks', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
      },
      body: JSON.stringify({ id, title }),
    });
  } catch {
    throw new TaskApiError(
      'Couldn’t save the task. Your title is still here. Try again.',
      { uncertain: true },
    );
  }

  return parseTaskResponse(
    response,
    'Couldn’t save the task. Your title is still here. Try again.',
  );
}

export async function updateTaskCompletion({ csrfToken, taskId, completed }) {
  const failureMessage = (
    'Couldn’t save the change. The last saved status is shown. Try again.'
  );
  let response;
  try {
    response = await fetch(`/api/v1/tasks/${taskId}`, {
      method: 'PATCH',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
      },
      body: JSON.stringify({ completed }),
    });
  } catch {
    throw new TaskApiError(failureMessage, {
      uncertain: true,
    });
  }

  return parseTaskResponse(response, failureMessage);
}
