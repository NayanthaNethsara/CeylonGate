import { useState, type FormEvent } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { SupervisorTrain } from "@/lib/api";
import { useCreateTrain, useUpdateTrain } from "@/lib/queries";
import { CLASS_CHOICES, parseStops } from "@/views/staff/railways/shared";

type Values = {
  trainNo: string;
  name: string;
  origin: string;
  destination: string;
  stops: string;
  depart: string;
  arrive: string;
  classes: string[];
  fares: Record<string, string>;
};

const NEW_TRAIN: Values = {
  trainNo: "",
  name: "",
  origin: "Kandy",
  destination: "Ella",
  stops: "Kandy, Peradeniya, Nanu Oya, Ella",
  depart: "09:15",
  arrive: "15:30",
  classes: ["first", "second"],
  fares: { first: "3000", second: "1500", observation: "4000" },
};

const FARE_FIELDS = [
  { key: "first", label: "1st class fare (LKR)" },
  { key: "second", label: "2nd class fare (LKR)" },
  { key: "observation", label: "Observation fare (LKR)" },
];

function valuesOf(train: SupervisorTrain): Values {
  return {
    trainNo: train.train_no,
    name: train.name,
    origin: train.origin,
    destination: train.destination,
    stops: train.stops.join(", "),
    depart: train.depart_time,
    arrive: train.arrive_time,
    classes: train.classes,
    fares: Object.fromEntries(
      FARE_FIELDS.map(({ key }) => [key, String(train.fares_lkr[key] ?? "")]),
    ),
  };
}

/** Adds a train service, or edits the schedule and fares of `train` when it is given. */
export function TrainForm({ train, onDone }: { train?: SupervisorTrain; onDone: () => void }) {
  const createTrain = useCreateTrain();
  const updateTrain = useUpdateTrain();
  const editing = train !== undefined;
  const action = editing ? updateTrain : createTrain;
  const prefix = editing ? "edit" : "new";
  const [values, setValues] = useState<Values>(() => (train ? valuesOf(train) : NEW_TRAIN));

  const set = (changes: Partial<Values>) => setValues((current) => ({ ...current, ...changes }));
  const setFare = (key: string, value: string) =>
    setValues((current) => ({ ...current, fares: { ...current.fares, [key]: value } }));

  function fares(): Record<string, number> {
    const result: Record<string, number> = {};
    for (const { key } of FARE_FIELDS) {
      const offered = editing || values.classes.includes(key);
      if (offered && Number(values.fares[key]) > 0) result[key] = Number(values.fares[key]);
    }
    return result;
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const schedule = {
      name: values.name.trim(),
      origin: values.origin.trim(),
      destination: values.destination.trim(),
      stops: parseStops(values.stops),
      depart_time: values.depart,
      arrive_time: values.arrive,
      fares_lkr: fares(),
    };
    if (editing) {
      updateTrain.mutate({ trainNo: train.train_no, ...schedule }, { onSuccess: onDone });
      return;
    }
    if (values.classes.length === 0) return;
    createTrain.mutate(
      { train_no: values.trainNo.trim(), classes: values.classes, ...schedule },
      { onSuccess: onDone },
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {editing
            ? `Edit schedule & fares · ${train.train_no} ${train.name}`
            : "Add train service"}
        </CardTitle>
      </CardHeader>
      <form onSubmit={submit} className="contents">
        <CardContent>
          {action.error && (
            <Alert variant="destructive" className="mb-4">
              <AlertDescription>{action.error.message}</AlertDescription>
            </Alert>
          )}
          <FieldGroup className="grid gap-4 sm:grid-cols-3">
            {!editing && (
              <Field>
                <FieldLabel htmlFor="train-no">Train number (4 digits)</FieldLabel>
                <Input
                  id="train-no"
                  required
                  pattern="\d{4}"
                  placeholder="1099"
                  value={values.trainNo}
                  onChange={(event) => set({ trainNo: event.target.value })}
                />
              </Field>
            )}
            <Field className={editing ? "sm:col-span-3" : "sm:col-span-2"}>
              <FieldLabel htmlFor={`${prefix}-name`}>Service name</FieldLabel>
              <Input
                id={`${prefix}-name`}
                required
                placeholder="Kandy Flyer"
                value={values.name}
                onChange={(event) => set({ name: event.target.value })}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor={`${prefix}-origin`}>Origin</FieldLabel>
              <Input
                id={`${prefix}-origin`}
                required
                value={values.origin}
                onChange={(event) => set({ origin: event.target.value })}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor={`${prefix}-dest`}>Destination</FieldLabel>
              <Input
                id={`${prefix}-dest`}
                required
                value={values.destination}
                onChange={(event) => set({ destination: event.target.value })}
              />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field>
                <FieldLabel htmlFor={`${prefix}-depart`}>Departs</FieldLabel>
                <Input
                  id={`${prefix}-depart`}
                  type="time"
                  required
                  value={values.depart}
                  onChange={(event) => set({ depart: event.target.value })}
                />
              </Field>
              <Field>
                <FieldLabel htmlFor={`${prefix}-arrive`}>Arrives</FieldLabel>
                <Input
                  id={`${prefix}-arrive`}
                  type="time"
                  required
                  value={values.arrive}
                  onChange={(event) => set({ arrive: event.target.value })}
                />
              </Field>
            </div>
            <Field className="sm:col-span-3">
              <FieldLabel htmlFor={`${prefix}-stops`}>Stops (comma separated)</FieldLabel>
              <Input
                id={`${prefix}-stops`}
                value={values.stops}
                onChange={(event) => set({ stops: event.target.value })}
              />
            </Field>
            {!editing && (
              <div className="sm:col-span-3">
                <FieldLabel className="mb-2 block">Classes offered</FieldLabel>
                <div className="flex flex-wrap gap-4">
                  {CLASS_CHOICES.map((choice) => (
                    <Field key={choice.value} orientation="horizontal">
                      <Checkbox
                        id={`new-class-${choice.value}`}
                        checked={values.classes.includes(choice.value)}
                        onCheckedChange={(checked) =>
                          set({
                            classes: checked
                              ? [...values.classes, choice.value]
                              : values.classes.filter((item) => item !== choice.value),
                          })
                        }
                      />
                      <FieldLabel htmlFor={`new-class-${choice.value}`} className="font-normal">
                        {choice.label}
                      </FieldLabel>
                    </Field>
                  ))}
                </div>
              </div>
            )}
            {FARE_FIELDS.map(({ key, label }) => (
              <Field key={key}>
                <FieldLabel htmlFor={`${prefix}-fare-${key}`}>{label}</FieldLabel>
                <Input
                  id={`${prefix}-fare-${key}`}
                  type="number"
                  min={100}
                  value={values.fares[key]}
                  onChange={(event) => setFare(key, event.target.value)}
                />
              </Field>
            ))}
          </FieldGroup>
        </CardContent>
        <CardFooter className="gap-2">
          <Button
            type="submit"
            disabled={action.isPending || (!editing && values.classes.length === 0)}
          >
            {editing
              ? updateTrain.isPending
                ? "Saving…"
                : "Save schedule"
              : createTrain.isPending
                ? "Creating…"
                : "Create train & seed 21 days"}
          </Button>
          <Button type="button" variant="outline" onClick={onDone}>
            Cancel
          </Button>
        </CardFooter>
      </form>
    </Card>
  );
}
