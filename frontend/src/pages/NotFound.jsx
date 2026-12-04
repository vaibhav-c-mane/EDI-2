import { Link } from 'react-router-dom';
import { PageHeader } from '../components/ui.jsx';

export default function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" description="This address does not match any page in the system." />
      <Link to="/" className="btn btn-primary">Go to dashboard</Link>
    </>
  );
}
