import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import ProductCard from "../components/ProductCard";
import SafeLinkModal from "../components/SafeLinkModal";
import SmartLinkPreview, { ExtractionProgressSteps } from "../components/SmartLinkPreview";
import HomeFeedPage from "../pages/HomeFeedPage";
import { ToastProvider } from "../context/ToastContext";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: null }),
}));

vi.mock("../api/client", () => ({
  default: {
    get: vi.fn().mockResolvedValue({ data: [] }),
    post: vi.fn().mockResolvedValue({ data: {} }),
  },
}));

function renderWithProviders(ui) {
  return render(
    <MemoryRouter>
      <ToastProvider>
        {ui}
      </ToastProvider>
    </MemoryRouter>
  );
}

describe("GatherCart UI Components", () => {
  it("renders ProductCard with community-reported price disclaimer and store badge", () => {
    const product = {
      id: "prod-1",
      title: "Stainless Steel Kettle",
      brand: "Pigeon",
      description: "Great for hostel rooms.",
      image_url: null,
      latest_observed_price: 799,
      latest_currency: "INR",
      contributor_username: "alice_shop",
      contributor_display_name: "Alice",
      likes_count: 4,
      comments_count: 2,
      saves_count: 3,
      is_saved: false,
      is_liked: false,
      created_at: new Date().toISOString(),
      primary_link: {
        id: "link-1",
        url: "https://www.amazon.in/dp/B09TEST",
        domain: "amazon.in",
        platform: "Amazon",
        is_suspicious: false,
      },
    };

    renderWithProviders(
      <ProductCard product={product} onLike={() => {}} />
    );

    expect(screen.getByText("Stainless Steel Kettle")).toBeInTheDocument();
    expect(screen.getByText("Amazon")).toBeInTheDocument();
    expect(screen.getByText("₹799")).toBeInTheDocument();
    expect(screen.getByText("Community reported — not independently verified")).toBeInTheDocument();
    expect(screen.getByText("@alice_shop")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
  });

  it("renders SafeLinkModal with suspicious warning and noopener link", () => {
    const onClose = vi.fn();
    renderWithProviders(
      <SafeLinkModal
        linkInfo={{
          url: "http://bit.ly/test",
          domain: "bit.ly",
          platform: "Other",
          is_suspicious: true,
          warning_reason: "Uses unencrypted HTTP instead of HTTPS. Uses a URL shortener.",
        }}
        onClose={onClose}
      />
    );

    expect(screen.getByText("Leaving GatherCart")).toBeInTheDocument();
    expect(screen.getByText("Safety Notice")).toBeInTheDocument();
    const anchor = screen.getByRole("link", { name: /Open bit\.ly/i });
    expect(anchor).toHaveAttribute("rel", "noopener noreferrer");
    expect(anchor).toHaveAttribute("target", "_blank");
  });

  it("renders SmartLinkPreview and ExtractionProgressSteps with manual fallback notice", () => {
    const preview = {
      store: { store_name: "Amazon" },
      extraction: {
        status: "restricted",
        failure_reason: "Amazon restricts automated metadata retrieval; enter or verify details manually.",
        checked_at: new Date().toISOString(),
      },
      detected: {
        title: null,
        image_url: null,
        category_slug: "other",
        price: null,
      },
    };
    const form = {
      title: "User Edited Kettle",
      brand: "Pigeon",
      platform: "Amazon",
      observed_price: "799",
      currency: "INR",
    };

    renderWithProviders(
      <>
        <ExtractionProgressSteps analyzing={false} preview={preview} />
        <SmartLinkPreview preview={preview} form={form} />
      </>
    );

    expect(screen.getByText("Manual completion ready")).toBeInTheDocument();
    expect(screen.getByText("User Edited Kettle")).toBeInTheDocument();
    expect(screen.getByText("₹799")).toBeInTheDocument();
  });

  it("renders HomeFeedPage AI smart search bar with URL detection", async () => {
    renderWithProviders(
      <HomeFeedPage />
    );

    const input = screen.getByPlaceholderText("Search any product or paste a shopping link...");
    expect(input).toBeInTheDocument();
    expect(input).toHaveAttribute("name", "search");
    expect(screen.getByLabelText("Filter by category")).toBeInTheDocument();
    expect(screen.getByLabelText("Filter by store")).toBeInTheDocument();
    expect(screen.getByText("Lowest Verified Prices")).toBeInTheDocument();
    expect(
      screen.getByText("Community-Reported Finds & Pending Submissions")
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Compare prices across multiple shopping platforms with AI, or browse community-shared finds below."
      )
    ).toBeInTheDocument();

    fireEvent.change(input, {
      target: { value: "https://www.zepto.com/pn/amul-taaza-milk/pvid/123" },
    });
    expect(screen.getByText("URL")).toBeInTheDocument();
  });
});