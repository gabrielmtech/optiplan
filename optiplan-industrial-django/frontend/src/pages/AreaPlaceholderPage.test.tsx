import { render, screen } from "@testing-library/react";
import { AREAS } from "../navigation/areas";
import { AreaPlaceholderPage } from "./AreaPlaceholderPage";

describe("AreaPlaceholderPage", () => {
  it("declara que a área não está implementada e não exibe números", () => {
    const area = AREAS.find((a) => a.key === "inventory")!;
    render(<AreaPlaceholderPage area={area} />);
    expect(screen.getByText("Em construção")).toBeInTheDocument();
    expect(screen.getByText(/ainda não possui funcionalidades implementadas/i)).toBeInTheDocument();
    expect(screen.getByText(/nenhuma informação desta tela representa dados reais/i)).toBeInTheDocument();
    expect(screen.getByText(/\/api\/inventory\//)).toBeInTheDocument();
    expect(screen.getByText(/Pré-requisito/)).toBeInTheDocument();
    expect(screen.queryByText(/\d{2,}/)).toBeNull();
  });
});
