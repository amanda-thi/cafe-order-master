import Card from '../components/ui/Card.jsx';
import PageHeader from '../components/ui/PageHeader.jsx';
import { EmptyState } from '../components/ui/States.jsx';
import Table from '../components/ui/Table.jsx';

/** Page scaffold for a later phase. Pass `columns` to preview a table structure. */
export default function PlaceholderPage({ title, description, icon, columns }) {
  const empty = <EmptyState icon={icon} title="Belum tersedia" description="Fitur ini dibuat pada tahap berikutnya." />;
  return (
    <>
      <PageHeader title={title} description={description} />
      <Card>{columns ? <Table caption={title} columns={columns} empty={empty} /> : empty}</Card>
    </>
  );
}
