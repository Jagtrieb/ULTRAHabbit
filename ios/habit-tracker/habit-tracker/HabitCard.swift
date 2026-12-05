import SwiftUI

extension Color{
    static let cardBundle: [Color] = [
        .cardColor1,
        .cardColor2,
        .cardColor3
    ]
}

struct HabitCard: View {
    let habitName: String
    let streak: Int
    let isCheckedToday: Bool
    let backColor: Color
    let onCheckIn: () -> Void
    
    
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(habitName)
                .font(.largeTitle)
                .fontWeight(.bold)
                .foregroundStyle(.white)
                .lineLimit(1)
                .minimumScaleFactor(0.6)

            Spacer(minLength: 0)

            HStack {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text("\(streak)")
                        .font(.system(size: 42, weight: .bold, design: .rounded))
                    Text((streak == 1 ? "day " : "days ") + "streak")
                        .font(.title2)
                        .fontWeight(.semibold)
                }
                .foregroundStyle(.white)
                .lineLimit(1)
                .minimumScaleFactor(0.7)

                Spacer()

                Button (action: onCheckIn) {
                    Text(isCheckedToday ? "Done" : "Check in")
                        .font(.title3)
                        .fontWeight(.semibold)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 6)
                }
                .buttonStyle(.borderedProminent)
                .tint(.white)
                .buttonBorderShape(.capsule)
                .foregroundStyle(.black)
                .disabled(isCheckedToday)
            }
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .topLeading)
        .containerRelativeFrame(.vertical, alignment: .topLeading) { height, _ in
            height * 0.2
        }
        .background(backColor, in: RoundedRectangle(cornerRadius: 20))
    }
}

#Preview {
    VStack{
        HabitCard(
            habitName: "Pull-ups",
            streak: 7,
            isCheckedToday: true,
            backColor: .blue,
            onCheckIn: {}
        )
    }
    .padding()
}
