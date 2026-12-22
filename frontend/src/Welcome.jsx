import PropTypes from 'prop-types';

export default function Welcome({ children = null, message, signInRef }) {
  return (
    <main
      className="welcome-shell"
      id="main-content"
      aria-labelledby="welcome-title"
    >
      <section className="welcome-copy">
        <p className="eyebrow">Pilot team workspace</p>
        <h1 id="welcome-title">One place for your tasks.</h1>
        <p className="privacy-lead">
          Sign in with company SSO to open your private pilot task list.
          Provider tokens stay on the server, and task data is shown only
          after your session is verified.
        </p>
        <a
          className="primary-link-button"
          href="/auth/login"
          ref={signInRef}
          role="button"
        >
          Sign in with company SSO
        </a>
        <p className="pilot-note" role="status">
          Locked to the approved pilot group.
        </p>
        {message !== '' && <p role="alert">{message}</p>}
        {children && (
          <section className="preview-access" aria-label="Local preview access">
            {children}
          </section>
        )}
      </section>
      <section className="checklist-art" aria-label="Checklist illustration">
        <h2>Simple To-Do List</h2>
        <div className="art-card art-card-first">
          <span aria-hidden="true">✓</span>
          <p>Plan the launch review</p>
        </div>
        <div className="art-card">
          <span aria-hidden="true">○</span>
          <p>Confirm the pilot support rota</p>
        </div>
        <div className="art-card">
          <span aria-hidden="true">○</span>
          <p>Send the team closeout notes</p>
        </div>
      </section>
    </main>
  );
}

Welcome.propTypes = {
  children: PropTypes.node,
  message: PropTypes.string.isRequired,
  signInRef: PropTypes.shape({
    current: PropTypes.oneOfType([
      PropTypes.object,
      PropTypes.oneOf([null]),
    ]),
  }).isRequired,
};
