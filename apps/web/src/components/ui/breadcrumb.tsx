import { ChevronRight, Home } from "lucide-react";
import { Link } from "react-router-dom";

export function Breadcrumb({ current }: { current: string }) {
  return (
    <nav aria-label="Breadcrumb" className="breadcrumb">
      <Link aria-label="Home" to="/">
        <Home aria-hidden="true" size={15} />
      </Link>
      <ChevronRight aria-hidden="true" size={14} />
      <span aria-current="page">{current}</span>
    </nav>
  );
}
