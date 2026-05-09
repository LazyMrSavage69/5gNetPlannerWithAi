import { FormEvent, useState } from "react";

import { Button } from "../UI/Button";
import { Input } from "../UI/Input";

type CitySearchControlProps = {
  onResult: (latitude: number, longitude: number, cityName: string) => void;
};

type NominatimResult = {
  lat: string;
  lon: string;
  display_name: string;
};

export function CitySearchControl({ onResult }: CitySearchControlProps) {
  const [city, setCity] = useState("");
  const [loading, setLoading] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!city.trim()) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({
        q: city,
        format: "json",
        limit: "1",
      });
      const response = await fetch(`https://nominatim.openstreetmap.org/search?${params.toString()}`);
      const data = (await response.json()) as NominatimResult[];
      const first = data[0];
      if (!first) return;
      onResult(Number(first.lat), Number(first.lon), first.display_name);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form
      onSubmit={onSubmit}
      className="absolute left-3 top-3 z-10 w-80 rounded-md bg-slate-900/95 p-3 shadow-lg"
    >
      <Input
        label="City Search"
        placeholder="Paris, Lyon, Marseille..."
        value={city}
        onChange={(event) => setCity(event.target.value)}
      />
      <Button className="mt-2 w-full" disabled={loading} type="submit">
        {loading ? "Searching..." : "Fly To City"}
      </Button>
    </form>
  );
}
